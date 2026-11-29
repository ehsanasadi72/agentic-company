from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from agentic_company.chat_transcript import (ChatTranscriptError, build_chat_transcript,
                                      reauthorize_and_build_chat_transcript)
from agentic_company.conversation_runs import link_queued_run
from agentic_company.db import ModelRunRow, make_session_factory
from agentic_company.main import create_app
from agentic_company.model_run_results import finalize_conversation_run
from agentic_company.model_runs import claim_model_dispatch, prepare_priced_model_run
from agentic_company.oidc import SecuritySettings
from test_model_connections import master_key  # noqa: F401
from test_model_run_results import price
from test_model_runs import setup


def add_message_turn(client, wid, cid, content):
    base = f"/api/workspaces/{wid}/conversations/{cid}"
    message = client.post(base + "/messages", json={"request_id": str(uuid4()),
                                                    "content": content}).json()
    key = str(uuid4())
    turn = client.post(base + "/turns", json={"request_id": key,
                                              "message_id": message["id"]}).json()
    return message, turn, key


def test_transcript_interleaves_only_settled_replies_and_blocks_unresolved_history(tmp_path, master_key):
    url = f"sqlite:///{tmp_path / 'chat.db'}"
    with TestClient(create_app(url)) as client:
        wid, agent, _, provider, model = setup(client)
        price(client, wid, provider, model, 0, 1_000_000)
        base = f"/api/workspaces/{wid}/conversations"
        conv = client.post(base, json={"request_id": str(uuid4()), "title": "Private",
                                       "agent_id": agent}).json()
        first, first_turn, first_key = add_message_turn(client, wid, conv["id"], "First question")
        engine, factory = make_session_factory(url)
        with factory.begin() as session:
            run_id = prepare_priced_model_run(session, wid, first_key, agent, 20, 20).id
        with factory.begin() as session:
            link_queued_run(session, SecuritySettings(), "local-operator", wid,
                            conv["id"], first_turn["id"], run_id)
        with factory.begin() as session:
            assert claim_model_dispatch(session, wid, run_id)
        with factory.begin() as session:
            finalize_conversation_run(session, wid, run_id, first_turn["id"], "First response", 10, 10)
        second, second_turn, second_key = add_message_turn(client, wid, conv["id"], "Second question")
        with factory() as session:
            transcript = build_chat_transcript(session, wid, conv["id"], "local-operator", second["id"])
            assert [(item.role, item.content) for item in transcript.items] == [
                ("user", "First question"), ("assistant", "First response"), ("user", "Second question")]
            assert transcript.user_count == 2 and transcript.assistant_count == 1
            assert transcript.sha256 == build_chat_transcript(session, wid, conv["id"], "local-operator", second["id"]).sha256
            assert "First response" not in repr(transcript)
            with pytest.raises(Exception, match="CONVERSATION_NOT_FOUND"):
                build_chat_transcript(session, str(uuid4()), conv["id"], "local-operator", second["id"])
        with factory.begin() as session:
            assert reauthorize_and_build_chat_transcript(session, SecuritySettings(), "local-operator",
                wid, conv["id"], second["id"]).sha256 == transcript.sha256
            with pytest.raises(Exception, match="MEMBERSHIP_REQUIRED"):
                reauthorize_and_build_chat_transcript(session, SecuritySettings(), "other-actor",
                    wid, conv["id"], second["id"])
        with factory.begin() as session:
            queued = prepare_priced_model_run(session, wid, second_key, agent, 20, 20).id
        with factory.begin() as session:
            link_queued_run(session, SecuritySettings(), "local-operator", wid,
                            conv["id"], second_turn["id"], queued)
        third, _, _ = add_message_turn(client, wid, conv["id"], "Third question")
        with factory() as session:
            with pytest.raises(ChatTranscriptError, match="PRIOR_TURN_UNRESOLVED"):
                build_chat_transcript(session, wid, conv["id"], "local-operator", third["id"])
        with factory.begin() as session:
            session.get(ModelRunRow, run_id).state = "unknown"
        with factory() as session:
            with pytest.raises(ChatTranscriptError, match="PRIOR_RESPONSE_UNVERIFIED"):
                build_chat_transcript(session, wid, conv["id"], "local-operator", second["id"])
        engine.dispose()
