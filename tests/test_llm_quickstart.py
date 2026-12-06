"""Keep the published bilingual workflow examples loadable and executable."""
import json
from pathlib import Path
import re
import tempfile
import time

from qt_test_support import QtTestCase
from PyQt6.QtCore import QPoint
from core.event_bus import bus
from core.signals import BUILTIN_VALUE_TYPES
from core.workflow import output_ports, validate_document
from functions.func_actions import stop_event
from nodes import NODE_REGISTRY
from ui.main_window import MainWindow
from ui.graph_items import NodeItem

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ("LLM_WORKFLOW_QUICKSTART.md", "LLM_WORKFLOW_QUICKSTART.en.md")


def examples(filename):
    text = (ROOT / "docs" / filename).read_text(encoding="utf-8")
    return [json.loads(block) for block in re.findall(r"```json\s*\n(.*?)\n```", text, re.S)]


def dispose(window):
    window.engine.thread_pool.waitForDone(5000)
    window.close()
    for signal, slot in (
        (bus.node_status_changed, window.engine._on_node_status_changed),
        (bus.run_node_status_changed, window.engine._on_run_node_status_changed),
        (bus.log_emitted, window.append_log),
        (bus.dag_completed, window._on_dag_completed),
        (bus.run_dag_completed, window._on_run_dag_completed),
        (bus.blueprint_jump_requested, window.handle_blueprint_jump),
        (bus.run_blueprint_jump_requested, window._on_run_blueprint_jump),
    ):
        signal.disconnect(slot)


class LLMQuickstartTests(QtTestCase):
    def test_feedback_survives_undo_redo_save_and_reopen(self):
        window = MainWindow()
        def feedback():
            return {tuple(edge[:4]) for edge in window.scene.execution_edges() if edge[4]}

        try:
            with tempfile.TemporaryDirectory() as directory:
                for name in ("daily.json", "1.json"):
                    with self.subTest(workflow=name):
                        self.assertTrue(window.load_graph_from_json(str(ROOT / "tests/fixtures" / name)))
                        original = feedback()
                        self.assertTrue(original)
                        node = next(n for n in window.scene.items() if isinstance(n, NodeItem))
                        node.moveBy(20, 0)
                        self.assertTrue(window.view.undo())
                        self.assertEqual(feedback(), original)
                        self.assertTrue(window.view.redo())
                        self.assertEqual(feedback(), original)
                        path = Path(directory) / name
                        window.save_graph_to_json(str(path))
                        data = json.loads(path.read_text(encoding="utf-8"))
                        self.assertEqual(sum(e.get("is_feedback", False) for e in data["edges"]), len(original))
                        data["edges"].reverse()
                        path.write_text(json.dumps(data), encoding="utf-8")
                        self.assertTrue(window.load_graph_from_json(str(path)))
                        self.assertEqual(feedback(), original)
                        specs = {n.id: {"name": n.node_type, "config": n.get_config()}
                                 for n in window.scene.items() if isinstance(n, NodeItem)}
                        window.engine.load_from_ui(specs, window.scene.execution_edges())
                        compiled = {(a, d["src_port"], b, d["tgt_port"])
                                    for a, b, d in window.engine.graph.edges(data=True) if d["is_feedback"]}
                        self.assertEqual(compiled, original)
        finally:
            dispose(window)

    def test_new_text_wait_memory_display_chain_uses_wires_end_to_end(self):
        from unittest.mock import patch
        from functions.func_memory import vault

        window = MainWindow()
        try:
            chain = [window.view._add_node_to_scene(name, QPoint(i * 220, 0))
                     for i, name in enumerate(("文本输入", "等待时间", "写入记忆", "读取记忆", "文本展示"))]
            chain[0].set_config({"文本内容": "只填一次", "存入变量名": ""})
            chain[1].set_config({"等待时长(s)": "0"})
            node_map = {n.id: n for n in chain}
            for source, target in zip(chain, chain[1:]):
                window.view._create_edge_from_data({
                    "src_id": source.id, "src_port": source.out_ports_names[0],
                    "tgt_id": target.id, "tgt_port": "IN",
                }, node_map)
            window.scene.refresh_feedback()
            with tempfile.TemporaryDirectory() as directory, patch.object(vault, "db_path", str(Path(directory) / "test.db")):
                vault._init_db()
                self.assertTrue(window.compile_and_run_dag())
                deadline = time.monotonic() + 5
                while window.engine.is_running and time.monotonic() < deadline:
                    self.app.processEvents()
                self.assertFalse(window.engine.is_running)
                self.assertFalse(window.engine.execution_failed)
                self.assertEqual(chain[-1].get_config()["展示内容"], "只填一次")
                self.assertEqual(vault.read("llm_context"), "只填一次")
                self.assertEqual(window.engine.results_cache[chain[-1].id]["value"], "只填一次")
        finally:
            dispose(window)

    def test_vision_shortcut_routes_matches_only_and_is_undoable(self):
        window = MainWindow()
        try:
            vision = window.view._add_node_to_scene("视觉寻图", QPoint(0, 0))
            router = window.view.add_vision_router(vision)
            self.assertEqual(router.out_ports_names, ["找到目标", "未找到"])
            self.assertEqual(window.scene.execution_edges()[0][:4], (vision.id, "OUT", router.id, "IN"))
            for found, expected in ((False, "未找到"), (True, "找到目标")):
                value = {"found": found}
                result = NODE_REGISTRY["信号分流器"]["func"](router.get_config(), {"__signals__": [{"value": value}]})
                self.assertEqual(result["active_ports"], [expected])
                self.assertEqual(result["value"], value)
            self.assertTrue(window.view.undo())
            self.assertEqual(window.scene.execution_edges(), [])
        finally:
            dispose(window)

    def test_merge_preserves_named_inputs_in_reverse_wire_order_and_on_reload(self):
        window = MainWindow()
        try:
            a, b, merge = [window.view._add_node_to_scene(name, QPoint(i * 200, 0))
                           for i, name in enumerate(("文本输入", "文本输入", "多文本合并"))]
            a.set_config({"文本内容": "first", "存入变量名": ""})
            b.set_config({"文本内容": "second", "存入变量名": ""})
            merge.set_config({"连接符": " / "})
            ids = {n.id: n for n in (a, b, merge)}
            merge_id = merge.id
            for src, port in ((b, "B"), (a, "A")):
                window.view._create_edge_from_data({"src_id": src.id, "src_port": "文本输出",
                                                    "tgt_id": merge.id, "tgt_port": port}, ids)
            with tempfile.TemporaryDirectory() as tmp:
                path = str(Path(tmp) / "merge.json")
                window.save_graph_to_json(path)
                self.assertTrue(window.load_graph_from_json(path))
                self.assertEqual([edge[3] for edge in window.scene.execution_edges()], ["B", "A"])
                self.assertTrue(window.compile_and_run_dag())
                deadline = time.monotonic() + 5
                while window.engine.is_running and time.monotonic() < deadline:
                    self.app.processEvents()
                self.assertFalse(window.engine.is_running)
                self.assertFalse(window.engine.execution_failed)
                self.assertEqual(window.engine.results_cache[merge_id]["value"], "first / second")
        finally:
            dispose(window)

    def test_bilingual_examples_keep_canonical_schema_topology_and_load_without_loss(self):
        documents = [examples(name) for name in GUIDES]
        self.assertEqual([len(items) for items in documents], [2, 2])
        for zh, en in zip(*documents):
            self.assertEqual(zh["edges"], en["edges"])
            self.assertEqual([n["id"] for n in zh["nodes"]], [n["id"] for n in en["nodes"]])
        window = MainWindow()
        try:
            with tempfile.TemporaryDirectory() as directory:
                for language_documents in documents:
                    for data in language_documents:
                        validate_document(data, NODE_REGISTRY)
                        for node in data["nodes"]:
                            meta = NODE_REGISTRY[node["type"]]
                            self.assertEqual(node["category"], meta["category"])
                            self.assertLessEqual(set(node["config"]), set(meta["schema"]))
                            self.assertEqual(set(node["signal_config"]["outputs"]), output_ports(node["type"], node["config"], NODE_REGISTRY))
                            self.assertIn(node["signal_config"]["input"]["type"], BUILTIN_VALUE_TYPES)
                        path = Path(directory) / "example.json"
                        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                        self.assertTrue(window.load_graph_from_json(str(path)))
                        serialized = window.view._serialize_scene()
                        self.assertEqual(len(serialized["nodes"]), len(data["nodes"]))
                        self.assertEqual(len(window.scene.connections), len(data["edges"]))
        finally:
            dispose(window)

    def test_text_examples_execute_in_both_languages_without_external_actions(self):
        window = MainWindow()
        try:
            with tempfile.TemporaryDirectory() as directory:
                for name in GUIDES:
                    data = examples(name)[0]
                    path = Path(directory) / "text.json"
                    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    stop_event.clear()
                    self.assertTrue(window.load_graph_from_json(str(path)))
                    self.assertTrue(window.compile_and_run_dag())
                    deadline = time.monotonic() + 5
                    while window.engine.is_running and time.monotonic() < deadline:
                        self.app.processEvents()
                    self.assertFalse(window.engine.is_running)
                    self.assertFalse(window.engine.execution_failed)
                    self.assertEqual(window.engine.global_context["greeting"], data["nodes"][0]["config"]["文本内容"])
        finally:
            dispose(window)
