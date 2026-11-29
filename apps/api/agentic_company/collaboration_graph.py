"""Bounded advisory LangGraph sub-agent, without shell, Git, or external tools."""
import os
from typing import Callable

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict, Field

from agentic_company.advisory_payload import AdviceState, advisory_messages, advisory_messages_sha256


class AdvisoryAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str = Field(min_length=15, max_length=1800)
    uncertainty: str = Field(default="", max_length=500)


def build_advice_graph(adviser: Callable[[AdviceState], AdvisoryAnswer], saver):
    def advise(state: AdviceState):
        answer = adviser(state)
        if not isinstance(answer, AdvisoryAnswer):
            answer = AdvisoryAnswer.model_validate(answer)
        return {"advice": answer.model_dump()}
    g = StateGraph(AdviceState)
    g.add_node("adviser", advise)
    g.add_edge(START, "adviser")
    g.add_edge("adviser", END)
    return g.compile(checkpointer=saver)


def runtime_adviser(*, before_send: Callable[[str], None] | None = None) -> Callable[[AdviceState], AdvisoryAnswer]:
    from langchain_openai import ChatOpenAI
    from langchain_core.messages import HumanMessage, SystemMessage

    from agentic_company.secrets import read_secret
    key = read_secret("AGENTIC_COMPANY_COLLAB_API_KEY")
    model_name = os.getenv("AGENTIC_COMPANY_COLLAB_MODEL")
    if not key or key == "NOT_CONFIGURED" or not model_name:
        raise RuntimeError("MODEL_NOT_CONFIGURED")
    from agentic_company.model_endpoint import endpoint_options
    model = ChatOpenAI(model=model_name, api_key=key, timeout=35, max_retries=0, max_tokens=1100,
                       **endpoint_options("AGENTIC_COMPANY_COLLAB"))
    structured = model.with_structured_output(AdvisoryAnswer, method="json_schema")

    def adviser(state: AdviceState) -> AdvisoryAnswer:
        payload = advisory_messages(state)
        messages = [SystemMessage(content=payload[0]["content"]),
                    HumanMessage(content=payload[1]["content"])]
        if before_send is not None:
            before_send(advisory_messages_sha256(payload))
        response = structured.invoke(messages)
        return AdvisoryAnswer.model_validate(response)
    return adviser


def postgres_advice(database_url: str, consultation_id: str, context: AdviceState,
                    *, before_send: Callable[[str], None] | None = None) -> AdvisoryAnswer:
    from langgraph.checkpoint.postgres import PostgresSaver
    import os
    from agentic_company.checkpoint_schema import checkpoint_ready
    if not database_url.startswith("postgresql"):
        raise RuntimeError("CHECKPOINT_REQUIRES_POSTGRES")
    connection = database_url.replace("postgresql+psycopg://", "postgresql://", 1)
    with PostgresSaver.from_conn_string(connection) as saver:
        if os.getenv("AGENTIC_COMPANY_EXPECTED_DB_ROLE"):
            checkpoint_ready(database_url)
        else:
            saver.setup()
        adviser = runtime_adviser(before_send=before_send) if before_send is not None else runtime_adviser()
        graph = build_advice_graph(adviser, saver)
        value = graph.invoke(context, {"configurable": {"thread_id": "collab:" + consultation_id}})
        return AdvisoryAnswer.model_validate(value["advice"])
