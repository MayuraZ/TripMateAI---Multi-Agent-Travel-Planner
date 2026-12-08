"""
core/graphs.py
==============
The three architectures compared in the project, all using the same agents,
prompts, tool data and model:

  1. build_pipeline_graph() - SEQUENTIAL PIPELINE (your existing design)
        flight -> hotel -> weather -> itinerary -> final

  2. build_hub_graph() - SUPERVISOR HUB (new, for RQ2)
        Every agent reports back to a supervisor. The supervisor decides which
        specialist works next and, once a plan exists, REVIEWS it and may send
        one agent back with feedback. One review = one "coordination round".

  3. run_single_agent() - SINGLE AGENT (new, baseline for RQ1)
        One LLM gets all the tool data, writes the whole plan, then checks and
        revises it while it still has token budget left (equal compute).
"""
import operator
from typing import Annotated, TypedDict

from langchain_core.messages import AnyMessage, HumanMessage
from langgraph.graph import END, START, StateGraph

from core import prompts
from core.agents import AGENT_FUNCTIONS, hotel_block, weather_block
from core.context import RunContext, get_ctx
from core.json_utils import extract_json

SPECIALISTS = ["flight_agent", "hotel_agent", "weather_agent"]
ALL_AGENTS = SPECIALISTS + ["itinerary_agent", "final_agent"]


# ======================================================================
# Shared state
# ======================================================================
class TravelState(TypedDict):
    messages: Annotated[list[AnyMessage], operator.add]   # chat history (web app)
    user_query: str
    tool_data: dict          # raw tool outputs: airports, airlines, hotels{city}, weather{city}
    flight_results: str      # Flight Agent output (JSON text)
    hotel_results: str       # Hotel Agent output (JSON text)
    weather_results: str     # Weather Agent output (JSON text)
    itinerary: str           # Itinerary Agent output (Markdown)
    final_plan: str          # Final Agent output (JSON summary + Markdown)
    done: list               # which agents have finished (hub uses this)
    next: str                # hub: who runs next
    round: int               # hub: review rounds used so far
    finished: bool           # hub: supervisor accepted the plan
    feedback: dict           # hub: {agent_name: feedback sentence}


def initial_state(user_query: str, tool_data: dict) -> dict:
    return {
        "messages": [HumanMessage(content=user_query)],
        "user_query": user_query, "tool_data": tool_data,
        "flight_results": "", "hotel_results": "", "weather_results": "",
        "itinerary": "", "final_plan": "",
        "done": [], "next": "", "round": 0, "finished": False, "feedback": {},
    }


# ======================================================================
# 1. Sequential pipeline (existing design)
# ======================================================================
def build_pipeline_graph(checkpointer=None):
    graph = StateGraph(TravelState)
    for name in ALL_AGENTS:
        graph.add_node(name, AGENT_FUNCTIONS[name])
    graph.add_edge(START, "flight_agent")
    graph.add_edge("flight_agent", "hotel_agent")
    graph.add_edge("hotel_agent", "weather_agent")
    graph.add_edge("weather_agent", "itinerary_agent")
    graph.add_edge("itinerary_agent", "final_agent")
    graph.add_edge("final_agent", END)
    return graph.compile(checkpointer=checkpointer)


# ======================================================================
# 2. Supervisor hub (RQ2)
# ======================================================================
SUPERVISOR_EST_TOKENS = 700   # rough cost of one routing decision
REVIEW_EST_TOKENS = 3500      # rough cost of one plan review


def _allowed_next(done: set) -> list:
    """Which agents may run now, respecting data dependencies:
    the itinerary needs all 3 specialists; the final agent needs the itinerary."""
    pending = [a for a in SPECIALISTS if a not in done]
    if pending:
        return pending
    if "itinerary_agent" not in done:
        return ["itinerary_agent"]
    if "final_agent" not in done:
        return ["final_agent"]
    return []


def supervisor_node(state, config):
    ctx = get_ctx(config)
    tracker = ctx.llm.tracker
    allowed = _allowed_next(set(state.get("done") or []))

    # Everything is done -> review the plan, or stop
    if not allowed:
        revision_cost = REVIEW_EST_TOKENS + tracker.agent_tokens("final_agent") + tracker.agent_tokens("itinerary_agent")
        if not state.get("finished") and state.get("round", 0) < ctx.max_rounds and tracker.can_afford(revision_cost):
            return {"next": "review"}
        return {"next": END}

    # Only one option -> no need to spend tokens asking the LLM
    if len(allowed) == 1:
        ctx.routing_log.append({"choice": allowed[0], "by": "rule"})
        return {"next": allowed[0]}

    # Several options -> ask the supervisor LLM (if budget allows)
    choice = allowed[0]
    by = "default"
    if tracker.can_afford(SUPERVISOR_EST_TOKENS):
        user = prompts.fill(prompts.SUPERVISOR_USER, query=state["user_query"],
                            done=", ".join(state.get("done") or []) or "nothing yet",
                            allowed=", ".join(allowed))
        answer = extract_json(ctx.llm.call("supervisor", prompts.SUPERVISOR_SYSTEM, user, 60)) or {}
        if answer.get("next") in allowed:
            choice, by = answer["next"], "llm"
        else:
            by = "fallback"     # LLM gave an invalid name -> use the default order
    ctx.routing_log.append({"choice": choice, "by": by})
    return {"next": choice}


"""One coordination round: the supervisor reviews the final plan and either
    accepts it or sends ONE agent back with feedback (then itinerary + final rerun)."""
def review_node(state, config):
    ctx = get_ctx(config)
    user = prompts.fill(prompts.REVIEW_USER, query=state["user_query"], plan=state["final_plan"][:6000])
    answer = extract_json(ctx.llm.call("review", prompts.REVIEW_SYSTEM, user, 200)) or {}
    new_round = state.get("round", 0) + 1

    agent = answer.get("agent")
    if answer.get("action") == "revise" and agent in SPECIALISTS + ["itinerary_agent"]:
        redo = {agent, "itinerary_agent", "final_agent"}
        done = [a for a in (state.get("done") or []) if a not in redo]
        feedback = dict(state.get("feedback") or {})
        feedback[agent] = str(answer.get("feedback", "Improve your part of the plan."))[:400]
        ctx.routing_log.append({"choice": f"revise:{agent}", "by": "review"})
        return {"done": done, "feedback": feedback, "round": new_round}

    ctx.routing_log.append({"choice": "finish", "by": "review"})
    return {"finished": True, "round": new_round}


def build_hub_graph(checkpointer=None):
    graph = StateGraph(TravelState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("review", review_node)
    for name in ALL_AGENTS:
        graph.add_node(name, AGENT_FUNCTIONS[name])
        graph.add_edge(name, "supervisor")        # every agent reports back to the supervisor
    graph.add_edge(START, "supervisor")
    graph.add_edge("review", "supervisor")
    routes = {name: name for name in ALL_AGENTS}
    routes["review"] = "review"
    routes[END] = END
    graph.add_conditional_edges("supervisor", lambda s: s["next"], routes)
    return graph.compile(checkpointer=checkpointer)


# ======================================================================
# 3. Single agent (RQ1 baseline)
# ======================================================================
SINGLE_MAX_TOKENS = 2400
SINGLE_MAX_ITERATIONS = 4   # 1 draft + up to 3 revisions


def run_single_agent(ctx: RunContext, user_query: str, tool_data: dict) -> dict:
    """Draft the whole plan in one call, then keep checking/revising while the
    token budget allows. The budget equals the team's compute, so both sides
    spend about the same number of tokens."""
    tracker = ctx.llm.tracker
    plan = ctx.llm.call(
        "single_agent", prompts.SINGLE_SYSTEM,
        prompts.fill(prompts.SINGLE_USER, query=user_query,
                     airports=str(tool_data.get("airports", ""))[:3000],
                     airlines=str(tool_data.get("airlines", ""))[:3000],
                     hotel_data=hotel_block(tool_data), weather_data=weather_block(tool_data),
                     final_format=prompts.FINAL_FORMAT),
        SINGLE_MAX_TOKENS)
    iterations = 1

    while iterations < SINGLE_MAX_ITERATIONS:
        last_call = tracker.calls[-1]["in"] + tracker.calls[-1]["out"]
        if not tracker.can_afford(last_call):     # stop before going over budget
            break
        plan = ctx.llm.call(
            "single_revise", prompts.SINGLE_SYSTEM,
            prompts.fill(prompts.SINGLE_REVISE_USER, query=user_query,
                         hotel_data=hotel_block(tool_data), weather_data=weather_block(tool_data),
                         previous_plan=plan, final_format=prompts.FINAL_FORMAT),
            SINGLE_MAX_TOKENS)
        iterations += 1

    return {"final_plan": plan, "iterations": iterations}
