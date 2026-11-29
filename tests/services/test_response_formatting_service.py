#!/usr/bin/env python3
"""
Unit tests for ResponseFormattingService.

Run from the project root:
    python tests/services/test_response_formatting_service.py

These tests exercise the formatter only. They do not initialize the
Coordinator, call specialist agents, or invoke external services.
"""

import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[2]
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

import pytest

from src.services.response_formatting_service import ResponseFormattingService
from src.models.portfolio_agent_response import PortfolioAgentResponse


@pytest.fixture
def formatter():
    return ResponseFormattingService()


@pytest.fixture
def routing_metadata():
    return {
        "candidate_agents": ["portfolio"],
        "routing_reasons": ["Portfolio intent detected"],
        "similarity_results": [],
    }


@pytest.fixture
def portfolio_response():
    return PortfolioAgentResponse(
        success=True,
        query="Summarise portfolio risk",
        facts={"total_customers": 1000},
        observations=[
            {
                "title": "Risk concentration",
                "description": "Risk is concentrated in selected segments",
            }
        ],
        risks=[
            {
                "title": "High-risk exposure",
                "description": "Elevated exposure in selected segments",
                "severity": "high",
            }
        ],
        trends=[
            {
                "title": "Increasing risk",
                "description": "Risk exposure has increased",
                "direction": "up",
            }
        ],
        opportunities=[
            {
                "title": "Portfolio optimisation",
                "description": "Review lower-risk segments",
            }
        ],
        evidence={"source": "PortfolioSummaryService"},
        message="Portfolio analysis completed successfully.",
    )


def _coordinator_response(agents, responses, routing_metadata):
    return {
        "success": True,
        "agents_invoked": agents,
        "responses": responses,
        "routing": routing_metadata,
    }


def test_portfolio_only_dataclass_is_formatted_and_serialized(
    formatter, portfolio_response, routing_metadata
):
    """Portfolio dataclass becomes a UI-ready dictionary section."""
    original = _coordinator_response(
        ["portfolio"], {"portfolio": portfolio_response}, routing_metadata
    )

    result = formatter.format_response(original)

    assert result["success"] is True
    assert result["response_type"] == "portfolio"
    assert result["title"] == "Portfolio Intelligence"
    assert len(result["sections"]) == 1
    assert result["sections"][0]["type"] == "portfolio"

    payload = result["sections"][0]["content"]
    assert isinstance(payload, dict)
    assert payload["success"] is True
    assert payload["query"] == portfolio_response.query
    assert payload["facts"] == portfolio_response.facts
    assert payload["observations"] == portfolio_response.observations
    assert payload["risks"] == portfolio_response.risks
    assert payload["trends"] == portfolio_response.trends
    assert payload["opportunities"] == portfolio_response.opportunities
    assert payload["evidence"] == portfolio_response.evidence
    assert payload["message"] == portfolio_response.message


def test_portfolio_dictionary_is_supported(
    formatter, portfolio_response, routing_metadata
):
    """A dictionary payload is accepted as well as the response dataclass."""
    payload = vars(portfolio_response)
    original = _coordinator_response(
        ["portfolio"], {"portfolio": payload}, routing_metadata
    )

    result = formatter.format_response(original)

    assert result["response_type"] == "portfolio"
    assert result["sections"][0]["content"] == payload


def test_portfolio_agent_failure_is_returned_as_controlled_failure(
    formatter, routing_metadata
):
    failed_response = PortfolioAgentResponse(
        success=False,
        query="Summarise portfolio risk",
        facts={},
        observations=[],
        risks=[],
        trends=[],
        opportunities=[],
        evidence={},
        message="Portfolio analysis failed.",
    )
    original = _coordinator_response(
        ["portfolio"], {"portfolio": failed_response}, routing_metadata
    )

    result = formatter.format_response(original)

    assert result["success"] is False
    assert result["response_type"] == "portfolio"
    assert "failed" in result["message"].lower()
    assert result["agents_invoked"] == ["portfolio"]
    assert result["routing"] == routing_metadata


@pytest.mark.parametrize(
    ("agents", "expected_types"),
    [
        (["policy", "portfolio"], ["text", "portfolio"]),
        (["customer", "portfolio"], ["customer", "portfolio"]),
        (
            ["policy", "customer", "portfolio"],
            ["text", "customer", "portfolio"],
        ),
        (["portfolio", "policy"], ["portfolio", "text"]),
    ],
)
def test_composite_responses_preserve_agent_order(
    formatter, portfolio_response, routing_metadata, agents, expected_types
):
    """Composite sections follow the actual Coordinator invocation order."""
    responses = {
        "policy": "Policy response text",
        "customer": {
            "success": True,
            "message": "Customer assessment completed.",
            "customer_profile": {},
            "assessment": {},
            "risk_summary": {},
        },
        "portfolio": portfolio_response,
    }
    original = _coordinator_response(agents, responses, routing_metadata)

    result = formatter.format_response(original)

    assert result["success"] is True
    assert result["response_type"] == "composite"
    assert [section["type"] for section in result["sections"]] == expected_types
    assert result["agents_invoked"] == agents
    assert result["routing"] == routing_metadata


def test_existing_formats_and_unknown_agent_fallback_are_preserved(
    formatter, routing_metadata
):
    """Regression checks for Policy, Customer, combined and fallback paths."""
    customer_payload = {
        "success": True,
        "message": "Customer assessment completed.",
        "customer_profile": {},
        "assessment": {},
        "risk_summary": {},
    }
    policy_response = _coordinator_response(
        ["policy"], {"policy": "Policy answer"}, routing_metadata
    )
    customer_response = _coordinator_response(
        ["customer"], {"customer": customer_payload}, routing_metadata
    )
    policy_customer_response = _coordinator_response(
        ["policy", "customer"],
        {"policy": "Policy answer", "customer": customer_payload},
        routing_metadata,
    )
    unknown_response = _coordinator_response(
        ["unknown"], {"unknown": {"success": True}}, routing_metadata
    )

    policy_result = formatter.format_response(policy_response)
    customer_result = formatter.format_response(customer_response)
    combined_result = formatter.format_response(policy_customer_response)
    unknown_result = formatter.format_response(unknown_response)

    assert policy_result["response_type"] == "policy"
    assert policy_result["sections"][0]["type"] == "text"

    assert customer_result["response_type"] == "customer"
    assert customer_result["sections"][0]["type"] == "customer"

    assert combined_result["response_type"] == "policy_customer"
    assert [section["type"] for section in combined_result["sections"]] == [
        "text",
        "customer",
    ]

    assert unknown_result is unknown_response


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__]))
