# -*- coding: utf-8 -*-
"""冒烟测试：种子数据完整性 + 四个页面可正常渲染（不需要真实 API Key）。"""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _positions():
    import json

    with open(ROOT / "data" / "seed_data.json", encoding="utf-8") as f:
        return json.load(f)["positions"]


def test_seed_data_schema():
    """每个岗位的统计口径必须自洽：占比合计为 1，题量、题目数、关键词齐备。"""
    positions = _positions()
    assert len(positions) >= 16

    for name, body in positions.items():
        written, interview = body["written"], body["interview"]
        assert abs(sum(t["占比"] for t in written["考点分布"]) - 1.0) < 0.01, name
        assert abs(sum(written["题型分布"].values()) - 1.0) < 0.01, name
        assert len(written["面经关键词"]) >= 10, name
        assert len(interview["专业面高频题"]) >= 5, name
        assert len(interview["行为面高频题"]) >= 3, name
        assert set(interview["轮次重点"]) == {"初面", "复面", "终面"}, name
        # 高频题按频次降序，图表才有意义
        freqs = [q["频次"] for q in interview["专业面高频题"]]
        assert freqs == sorted(freqs, reverse=True), name


@pytest.mark.parametrize("page", ["pages/4_dashboard.py", "pages/2_written.py",
                                 "pages/1_interview.py", "pages/3_profile.py",
                                 "pages/5_data_explorer.py"])
def test_pages_render(page):
    """五个页面在无 API Key、无历史记录时也应正常渲染。"""
    at = AppTest.from_file(str(ROOT / page), default_timeout=120).run()
    assert not at.exception, [e.message for e in at.exception]


def test_dashboard_position_switching():
    """看板切换岗位后不应抛异常（覆盖全部岗位）。"""
    at = AppTest.from_file(str(ROOT / "pages/4_dashboard.py"), default_timeout=90).run()
    for name in _positions():
        at.selectbox[0].set_value(name).run()
        assert not at.exception, name


def test_ai_without_key_raises_friendly_error():
    """未配置 Key 时，AI 调用应给出可操作的提示而非 401。"""
    from modules import ai_service

    with pytest.raises(RuntimeError, match="DeepSeek API"):
        ai_service.chat([{"role": "user", "content": "ping"}])


def test_chat_uses_configured_key(monkeypatch):
    """AI 调用应动态读取当前 Key，并放入 Authorization 请求头。"""
    import config
    from modules import ai_service

    seen = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "pong"}}]}

    def fake_post(url, headers=None, json=None, timeout=None):
        seen.update(url=url, headers=headers, payload=json)
        return FakeResponse()

    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "sk-test-env")
    monkeypatch.setattr(ai_service.requests, "post", fake_post)
    assert ai_service.chat([{"role": "user", "content": "ping"}]) == "pong"
    assert seen["headers"]["Authorization"] == "Bearer sk-test-env"
    assert seen["payload"]["messages"][0]["content"] == "ping"


def test_sidebar_api_key_input_roundtrip():
    """侧边栏可以填写并清除当前会话 Key，且不产生页面异常。"""
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=120).run()
    assert not at.exception, [e.message for e in at.exception]

    at.text_input(key="api_key_input").set_value("sk-test-session")
    [b for b in at.button if b.key == "save_user_api_key"][0].click().run()
    assert not at.exception, [e.message for e in at.exception]
    assert any("已填写" in c.value for c in at.caption)

    [b for b in at.button if b.key == "clear_user_api_key"][0].click().run()
    assert not at.exception, [e.message for e in at.exception]
    assert at.text_input(key="api_key_input").value == ""
    assert not any("已填写" in c.value for c in at.caption)


