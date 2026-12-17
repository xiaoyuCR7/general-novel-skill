"""MCP argument adapters keep public tool calls aligned with positional CLIs."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "scripts"
for p in (ROOT, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from skill_contract import _cli_contract  # noqa: E402

# MCP server 的依赖（mcp、pydantic）是可选的，核心 skill 为零依赖；
# 未安装时跳过而不是让整个模块导入失败。
try:
    import mcp_server.server as srv
    MCP_IMPORT_ERROR = None
except ImportError as exc:
    srv = None
    MCP_IMPORT_ERROR = exc


@unittest.skipIf(MCP_IMPORT_ERROR is not None,
                 "MCP server 可选依赖未安装：{}".format(MCP_IMPORT_ERROR))
class TestMcpPositionalQueries(unittest.TestCase):
    def _assert_cli_valid(self, script_name, args):
        parser = _cli_contract(SCRIPTS / f"{script_name}.py")
        self.assertIsNotNone(parser, script_name)
        parser.parse_args(args)

    def test_quality_trend_uses_book_dir_and_score_keeps_chapter(self):
        self.assertEqual(srv.QualityScoreInput(action="trend", book_dir="BOOK").book_dir, "BOOK")
        with self.assertRaises(ValueError):
            srv._quality_score_args("score", "BOOK", None, None)
        trend_args = srv._quality_score_args("trend", "BOOK", "IGNORED", 4)
        self.assertEqual(trend_args, ["trend", "--book-dir", "BOOK", "--from", "1", "--to", "999"])
        score_args = srv._quality_score_args("score", "BOOK", "CHAPTER", 4)
        self.assertEqual(score_args, ["score", "CHAPTER", "--chapter", "4", "--book-dir", "BOOK"])
        self._assert_cli_valid("quality_score", trend_args)
        self._assert_cli_valid("quality_score", score_args)

    def test_chapter_impact_does_not_require_node(self):
        args = srv._story_graph_args("impact", "BOOK", chapter=4)
        self.assertEqual(args, ["impact", "BOOK", "--chapter", "4"])
        self._assert_cli_valid("story_graph", args)

    def test_query_arguments_are_positional(self):
        self.assertEqual(srv._entity_index_args("semantic", "BOOK", "QUERY"), ["semantic", "BOOK", "QUERY"])
        self.assertEqual(srv._story_graph_args("query", "BOOK", "NODE"), ["query", "BOOK", "NODE"])
        self.assertEqual(srv._rag_retriever_args("query", "BOOK", "QUERY", 3), ["query", "BOOK", "QUERY", "--top", "3"])

    def test_story_graph_all_public_actions_match_cli_contract(self):
        cases = [
            srv._story_graph_args("build", "BOOK", from_scratch=True),
            srv._story_graph_args("query", "BOOK", "NODE", depth=2),
            srv._story_graph_args("impact", "BOOK", "NODE"),
            srv._story_graph_args("cascade", "BOOK", from_chapter=50, description="改主线"),
            srv._story_graph_args("update", "BOOK", chapter=37),
            srv._story_graph_args("export", "BOOK", output="graph.md"),
            srv._story_graph_args("status", "BOOK"),
        ]
        for args in cases:
            self._assert_cli_valid("story_graph", args)

    def test_story_graph_required_action_fields_fail_before_subprocess(self):
        with self.assertRaisesRegex(ValueError, "requires node"):
            srv._story_graph_args("query", "BOOK")
        with self.assertRaisesRegex(ValueError, "requires from_chapter"):
            srv._story_graph_args("cascade", "BOOK")
        with self.assertRaisesRegex(ValueError, "requires chapter"):
            srv._story_graph_args("update", "BOOK")

    def test_all_mcp_adapters_match_real_argparse_contracts(self):
        cases = [
            ("check_text", srv._check_text_args("ch1.md", 2000, 3500, "ledger.md", 1, True, True, True)),
            ("style_fingerprint", srv._style_fingerprint_args("extract", files=["ch1.md", "ch2.md"], output="fp.md")),
            ("style_fingerprint", srv._style_fingerprint_args("compare", current="fp.md", anchor="anchor.md")),
            ("rhythm_guard", srv._rhythm_guard_args("quota.md", "ch1.md", 1, "-,world_painting,中", gate_state=True)),
            ("deconstruct", srv._deconstruct_args("stats", file_path="ref.txt", output_dir="out.md")),
            ("deconstruct", srv._deconstruct_args("fingerprint", files=["a.md"], title="ref", tolerance=0.25)),
            ("outline_anchor", srv._outline_anchor_args("init", "BOOK", total=100, volumes=3)),
            ("outline_anchor", srv._outline_anchor_args("check", "BOOK", chapter=5, quota="A")),
            ("event_matrix", srv._event_matrix_args("recommend", "BOOK", event_type="conflict", chapter=5, gear="快")),
            ("entity_index", srv._entity_index_args("query", "BOOK", "陈默")),
            ("research_agent", srv._research_args("keywords", genre="都市", topic="外卖")),
            ("research_agent", srv._research_args("gaps", book_dir="BOOK", as_json=True)),
            ("research_agent", srv._research_args("store", book_dir="BOOK", dimension="职业", source="笔记")),
            ("research_agent", srv._research_args("plan", book_dir="BOOK", depth=2)),
            ("style_library", srv._style_library_args("import", book_dir="BOOK", name="cold", tags="都市,克制")),
            ("style_library", srv._style_library_args("search", tag="都市", keyword="冷峻")),
            ("style_library", srv._style_library_args("apply", style_id="s1", target="BOOK2")),
            ("style_library", srv._style_library_args("delete", style_id="s1", force=True)),
            ("content_expander", srv._content_expander_args("analyze", "ch1.md", target=3000, as_json=True)),
            ("content_expander", srv._content_expander_args("suggest", "ch1.md", strategy="冲突加码", num=3)),
            ("context_manager", srv._context_manager_args(srv.ContextManagerInput(action="select", chapter=5, book_dir="BOOK"))),
            ("context_manager", srv._context_manager_args(srv.ContextManagerInput(action="compact", chapter=5, book_dir="BOOK"))),
            ("novel_flow", srv._novel_flow_args("prepare", "BOOK", chapter=5, as_json=True)),
            ("novel_flow", srv._novel_flow_args("revise", "BOOK", from_chapter=3, description="改线")),
            ("beat_sheet_generator", srv._beat_sheet_args("expand", "BOOK", chapter=2, beat=1)),
            ("chapter_synthesizer", srv._chapter_synthesizer_args("check", "BOOK", chapter=2, manuscript="ch2.md")),
            ("gate_repair", srv._gate_repair_args("BOOK", chapter=2, markdown=True)),
            ("editorial_manager", srv._editorial_manager_args("need-human", "BOOK")),
            ("editorial_manager", srv._editorial_manager_args("snapshot", "BOOK", chapter=2)),
            ("hooks", srv._hooks_args("check-prose", book_dir="BOOK", file="ch2.md")),
            ("hooks", srv._hooks_args("guard-outline", book_dir="BOOK", chapter=2)),
            ("rag_retriever", srv._rag_retriever_args("query", "BOOK", "陈默", 4)),
            ("init_book", srv._init_book_args("书名", "都市", "番茄", parent_dir="D:/books", force=True)),
            ("chapter_transaction", srv._chapter_transaction_args("prepare", "BOOK", chapter=1, allow_unlocked_outline=True)),
            ("chapter_transaction", srv._chapter_transaction_args("validate", "BOOK", min_chars=2000, max_chars=4000, declare="-,world_painting,中")),
            ("chapter_transaction", srv._chapter_transaction_args("commit", "BOOK", self_review_confirmed=True)),
            ("tracking_delta", srv._tracking_delta_args("check", "delta.json", chapter_file="ch1.md", ledger="ledger.md")),
            ("tracking_delta", srv._tracking_delta_args("apply-summary", "delta.json", summary_file="summary.md")),
            ("timeline_manager", srv._timeline_manager_args("check", "BOOK", chapter=3, as_json=True)),
            ("author_preferences", srv._author_preferences_args("query", "BOOK", kind="style")),
            ("author_preferences", srv._author_preferences_args("remember", "BOOK", scope="project", scope_value="BOOK", kind="style", key="k", text="t", evidence="ok", expected_revision=0, author_confirmed=True)),
            ("source_materialize", srv._source_materialize_args("src.txt", "dst.md", text_json=True)),
        ]
        for script_name, args in cases:
            with self.subTest(script=script_name, args=args):
                self._assert_cli_valid(script_name, args)


if __name__ == "__main__":
    unittest.main(verbosity=2)
