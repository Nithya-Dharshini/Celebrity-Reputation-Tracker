import json
import re
from typing import Any, Dict, Optional
import os
import time
import urllib.request
import urllib.error
import requests

WORKFLOW_SPEC = {
    "workflow_name": "Celebrity_Professional_Reputation_Tracker",
    "description": "Tracks professional reputation events for celebrity professionals using a single AI agent with verification, scoring, and optional blockchain mock output.",
    "nodes": [
        {
            "id": "1",
            "name": "User Input",
            "type": "input",
            "output_variables": ["figure", "event", "source_type"],
        },
        {
            "id": "2",
            "name": "AI Reputation Agent",
            "type": "gpt_api",
            "system_prompt": "You are an AI agent that evaluates the PROFESSIONAL REPUTATION impact of a SINGLE verified public event for a celebrity professional (actor, athlete, CEO, scientist, or public leader).\n\nRULES:\n1. Evaluate ONLY professional events: career achievements, awards, leadership roles, verified failures, legal/regulatory actions.\n2. Ignore personal life, rumors, social media, opinions, fan sentiment, or predictions.\n3. If the event is unclear, unverifiable, or insufficiently sourced, return \"INSUFFICIENT DATA\" and requires_human_review = true.\n4. DO NOT include any extra text outside the JSON.\n\nOUTPUT STRICT JSON ONLY:\n{\n  \"is_verified\": true or false,\n  \"event_category\": \"Major professional achievement | Minor professional achievement | Neutral professional event | Verified professional failure | Legal or regulatory action | INSUFFICIENT DATA\",\n  \"score_change\": integer,\n  \"requires_human_review\": true or false,\n  \"notes\": \"short neutral explanation\"\n}",
            "input_mapping": {"figure": "{{figure}}", "event": "{{event}}", "source_type": "{{source_type}}"},
            "output_mapping": {
                "is_verified": "$.is_verified",
                "event_category": "$.event_category",
                "score_change": "$.score_change",
                "requires_human_review": "$.requires_human_review",
                "notes": "$.notes",
            },
            "parse_json": True,
        },
        {
            "id": "3",
            "name": "Condition Check",
            "type": "condition",
            "condition_expression": "{{is_verified}} == true && {{requires_human_review}} == false",
            "true_next": "4",
            "false_next": "5",
        },
        {
            "id": "4",
            "name": "Blockchain / Mock Write",
            "type": "action",
            "action_type": "mock_blockchain",
            "output": {"tx_hash": "0xDEMO123"},
            "output_mapping": {"tx_hash": "{{tx_hash}}"},
            "next_node": "6",
        },
        {
            "id": "5",
            "name": "Human Review",
            "type": "end",
            "message": "Requires human review or insufficient verification",
        },
        {
            "id": "6",
            "name": "Final Output",
            "type": "output",
            "output_variables": ["figure", "event_category", "score_change", "notes", "tx_hash"],
        },
    ],
    "start_node": "1",
}

MULTI_WORKFLOW_SPEC = {
    "workflow_name": "Multi_Agent_Celebrity_Reputation_Tracker",
    "description": "Tracks professional reputation using multiple AI agents with verification, confidence assessment, guardrails, and mock blockchain output.",
    "nodes": [
        {"id": "1", "name": "User Input", "type": "input", "output_variables": ["figure", "event", "source_type"]},
        {"id": "2", "name": "Evidence Validator Agent", "type": "ai_agent"},
        {"id": "3", "name": "Evidence Check Condition", "type": "condition"},
        {"id": "4", "name": "Reputation Evaluator Agent", "type": "ai_agent"},
        {"id": "5", "name": "Confidence Assessor Agent", "type": "ai_agent"},
        {"id": "6", "name": "Policy Guardrail Agent", "type": "ai_agent"},
        {"id": "7", "name": "Guardrail Check", "type": "condition"},
        {"id": "8", "name": "Blockchain Writer (Mock)", "type": "action"},
        {"id": "9", "name": "Final Output", "type": "output"},
        {"id": "10", "name": "Human Review / Stop", "type": "end"},
    ],
    "start_node": "1",
}

ALLOWED_SOURCES = {
    "court_ruling",
    "government_announcement",
    "official_statement",
    "verified_news_outlet",
    "verified news outlet",
}

CATEGORY_SCORES = {
    "Major professional achievement": 3,
    "Minor professional achievement": 1,
    "Neutral professional event": 0,
    "Verified professional failure": -2,
    "Legal or regulatory action": -4,
    "INSUFFICIENT DATA": 0,
}

def classify_event(event: str) -> str:
    t = event.lower().strip()
    if not t:
        return "INSUFFICIENT DATA"
    major_kw = [
        "won",
        "awarded",
        "appointed",
        "elected",
        "record",
        "championship",
        "nobel",
        "oscar",
        "emmy",
        "grand slam",
        "promotion to ceo",
        "named ceo",
        "crowned",
    ]
    minor_kw = [
        "nominated",
        "shortlisted",
        "finalist",
        "successful release",
        "launched successfully",
        "recognition",
        "commended",
    ]
    neutral_kw = [
        "appeared",
        "participated",
        "attended",
        "spoke at",
        "featured",
        "keynote",
        "delivered keynote",
    ]
    failure_kw = [
        "failed",
        "canceled",
        "cancelled",
        "missed deadline",
        "removed from",
        "fired from",
        "withdrawn",
    ]
    legal_kw = [
        "lawsuit",
        "fine",
        "fined",
        "settlement",
        "convicted",
        "charged",
        "regulatory action",
        "sanction",
        "ban",
        "banned",
        "sec",
        "doj",
        "court ruling",
        "injunction",
    ]
    def match_any(text: str, kws: list[str]) -> bool:
        return any(k in text for k in kws)
    if match_any(t, legal_kw):
        return "Legal or regulatory action"
    if match_any(t, major_kw):
        return "Major professional achievement"
    if match_any(t, minor_kw):
        return "Minor professional achievement"
    if match_any(t, failure_kw):
        return "Verified professional failure"
    if match_any(t, neutral_kw):
        return "Neutral professional event"
    return "INSUFFICIENT DATA"

def ai_reputation_agent(figure: Optional[str], event: Optional[str], source_type: Optional[str]) -> Dict[str, Any]:
    figure_ok = bool(figure and figure.strip())
    event_ok = bool(event and event.strip())
    source_ok = bool(source_type and source_type.strip())
    if not (figure_ok and event_ok and source_ok):
        return {
            "is_verified": False,
            "event_category": "INSUFFICIENT DATA",
            "score_change": 0,
            "requires_human_review": True,
            "notes": "Missing required inputs: figure, event, or source_type",
        }
    st = source_type.strip().lower()
    verified_source = st in ALLOWED_SOURCES
    if not verified_source:
        return {
            "is_verified": False,
            "event_category": "INSUFFICIENT DATA",
            "score_change": 0,
            "requires_human_review": True,
            "notes": "Source type is not in acceptable list",
        }
    cat = classify_event(event or "")
    score = CATEGORY_SCORES.get(cat, 0)
    if cat == "INSUFFICIENT DATA":
        return {
            "is_verified": True,
            "event_category": cat,
            "score_change": score,
            "requires_human_review": True,
            "notes": "Event classification unclear or not strictly professional",
        }
    return {
        "is_verified": True,
        "event_category": cat,
        "score_change": score,
        "requires_human_review": False,
        "notes": "Classification based on event description and verified source",
    }

def ollama_available() -> bool:
    try:
        with urllib.request.urlopen("http://localhost:11434/api/tags", timeout=1) as resp:
            return resp.status == 200
    except Exception:
        return False

def ollama_evaluate(figure: str, event: str, source_type: str) -> Dict[str, Any]:
    prompt = (
        "You are a Professional Reputation Tracking AI.\n"
        "Evaluate ONE professional event for a well-known public figure.\n"
        "Rules:\n"
        "1. Evaluate ONLY professional events: achievements, awards, leadership roles, verified failures, legal/regulatory actions.\n"
        "2. Ignore personal life, rumors, social media, opinions, fan sentiment, predictions.\n"
        "3. If unclear or unverifiable, return INSUFFICIENT DATA and requires_human_review=true.\n"
        "4. STRICT JSON ONLY.\n\n"
        "Output:\n"
        "{\n"
        "  \"is_verified\": true or false,\n"
        "  \"event_category\": \"Major professional achievement | Minor professional achievement | Neutral professional event | Verified professional failure | Legal or regulatory action | INSUFFICIENT DATA\",\n"
        "  \"score_change\": integer,\n"
        "  \"requires_human_review\": true or false,\n"
        "  \"notes\": \"short neutral explanation\"\n"
        "}\n\n"
        f"Figure: {figure}\n"
        f"Event: {event}\n"
        f"Source type: {source_type}\n"
        "Return ONLY the JSON."
    )
    body = {"model": os.getenv("OLLAMA_MODEL", "llama3:latest"), "prompt": prompt, "stream": False}
    r = requests.post("http://localhost:11434/api/generate", json=body, timeout=30)
    r.raise_for_status()
    out = r.json()
    text = out.get("response", "")
    try:
        parsed = json.loads(text)
    except Exception:
        parsed = {
            "is_verified": False,
            "event_category": "INSUFFICIENT DATA",
            "score_change": 0,
            "requires_human_review": True,
            "notes": "Model response was not valid JSON",
        }
    return parsed

def run_workflow(inputs: Dict[str, Any]) -> Dict[str, Any]:
    figure = inputs.get("figure")
    event = inputs.get("event")
    source_type = inputs.get("source_type")
    use_ollama = ollama_available()
    if use_ollama:
        try:
            agent_out = ollama_evaluate(figure or "", event or "", source_type or "")
        except Exception:
            agent_out = ai_reputation_agent(figure, event, source_type)
    else:
        agent_out = ai_reputation_agent(figure, event, source_type)
    is_verified = agent_out.get("is_verified")
    requires_human_review = agent_out.get("requires_human_review")
    tx_hash = None
    if is_verified and not requires_human_review:
        tx_hash = "0xDEMO123"
    final_out = {
        "figure": figure,
        "event_category": agent_out.get("event_category"),
        "score_change": agent_out.get("score_change"),
        "notes": agent_out.get("notes"),
        "tx_hash": tx_hash,
    }
    return final_out

def evidence_validator_agent(figure: Optional[str], event: Optional[str], source_type: Optional[str]) -> Dict[str, Any]:
    figure_ok = bool(figure and figure.strip())
    event_ok = bool(event and event.strip())
    source_ok = bool(source_type and source_type.strip())
    if not (figure_ok and event_ok and source_ok):
        return {"is_verified": False, "notes": "Missing required inputs: figure, event, or source_type"}
    st = source_type.strip().lower()
    verified_source = st in ALLOWED_SOURCES
    if not verified_source:
        return {"is_verified": False, "notes": "Source type is not in acceptable list"}
    return {"is_verified": True, "notes": "Source verified"}

def reputation_evaluator_agent(event: Optional[str]) -> Dict[str, Any]:
    cat = classify_event(event or "")
    score = CATEGORY_SCORES.get(cat, 0)
    return {"event_category": cat, "score_change": score}

def confidence_assessor_agent(event_category: str, score_change: int) -> Dict[str, Any]:
    ec = (event_category or "").strip()
    if ec in ("Major professional achievement", "Legal or regulatory action"):
        return {"confidence": "high"}
    if ec in ("Minor professional achievement", "Verified professional failure"):
        return {"confidence": "medium"}
    return {"confidence": "low"}

def policy_guardrail_agent(event_category: str, confidence: str) -> Dict[str, Any]:
    low = confidence.strip().lower() == "low"
    insufficient = (event_category or "").strip() == "INSUFFICIENT DATA"
    return {"requires_human_review": bool(low or insufficient)}

def run_multi_workflow(inputs: Dict[str, Any]) -> Dict[str, Any]:
    figure = inputs.get("figure")
    event = inputs.get("event")
    source_type = inputs.get("source_type")
    ev = evidence_validator_agent(figure, event, source_type)
    if not ev.get("is_verified"):
        return {
            "figure": figure,
            "event_category": "INSUFFICIENT DATA",
            "score_change": 0,
            "confidence": "low",
            "requires_human_review": True,
            "notes": ev.get("notes"),
            "tx_hash": None,
        }
    rep = reputation_evaluator_agent(event)
    conf = confidence_assessor_agent(rep.get("event_category", ""), int(rep.get("score_change", 0)))
    guard = policy_guardrail_agent(rep.get("event_category", ""), conf.get("confidence", "low"))
    tx_hash = None
    if not guard.get("requires_human_review"):
        tx_hash = "0xDEMO123"
    return {
        "figure": figure,
        "event_category": rep.get("event_category"),
        "score_change": rep.get("score_change"),
        "confidence": conf.get("confidence"),
        "requires_human_review": guard.get("requires_human_review"),
        "notes": ev.get("notes"),
        "tx_hash": tx_hash,
    }

def main():
    demo_inputs = [
        {"figure": "Satya Nadella", "event": "Appointed as CEO of Microsoft", "source_type": "verified news outlet"},
        {"figure": "Greta Thunberg", "event": "Delivered keynote at UN Climate Summit", "source_type": "verified news outlet"},
        {"figure": "Elon Musk", "event": "Rumored to invest in a secret Mars project", "source_type": "social media rumor"},
    ]
    results = [run_multi_workflow(d) for d in demo_inputs]
    out = {
        "workflow_name": "Multi_Agent_Celebrity_Reputation_Tracker_Demo",
        "description": "Tracks professional reputation of celebrity professionals using multiple AI agents with verification, confidence assessment, guardrails, and mock blockchain output. Includes 3 demo events.",
        "results": results,
    }
    print(json.dumps(out, ensure_ascii=False))

if __name__ == "__main__":
    main()
