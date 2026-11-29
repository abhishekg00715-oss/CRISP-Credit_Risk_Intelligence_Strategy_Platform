
from typing import Any, Dict


class ResponseFormattingService:
    """
    Formats Coordinator responses for channel/UI consumption while
    preserving orchestration and routing metadata.

    Responsibilities:
        - Transform response presentation.
        - Support individual and composite agent responses.
        - Preserve Coordinator-owned metadata.
        - Avoid reconstructing routing decisions.
        - Avoid specialist business logic.
    """

    PORTFOLIO_FIELDS = (
        "success",
        "query",
        "facts",
        "observations",
        "risks",
        "trends",
        "opportunities",
        "evidence",
        "message",
    )

    def format_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:

        if not response.get("success", False):
            return response

        agents = response.get("agents_invoked", [])

        if agents == ["policy"]:
            return self._format_policy_response(response)

        if agents == ["customer"]:
            return self._format_customer_response(response)

        if agents == ["portfolio"]:
            return self._format_portfolio_response(response)

        if "policy" in agents and "customer" in agents:
            if "portfolio" not in agents:
                return self._format_policy_customer_response(response)

        # Portfolio-containing composite responses
        if "portfolio" in agents:
            return self._format_composite_response(response)

        return response

    # ---------------------------------------------------------
    # Policy Response
    # ---------------------------------------------------------

    def _format_policy_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:

        formatted_response = {
            "success": True,
            "response_type": "policy",
            "title": "Policy Response",
            "sections": [
                {
                    "heading": "Answer",
                    "type": "text",
                    "content": response["responses"]["policy"],
                }
            ],
        }

        return self._with_metadata(formatted_response, response)

    # ---------------------------------------------------------
    # Customer Response
    # ---------------------------------------------------------

    def _format_customer_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:

        formatted_response = {
            "success": True,
            "response_type": "customer",
            "title": "Customer Assessment",
            "sections": [
                {
                    "heading": "Assessment",
                    "type": "customer",
                    "content": response["responses"]["customer"],
                }
            ],
        }

        return self._with_metadata(formatted_response, response)

    # ---------------------------------------------------------
    # Portfolio Response
    # ---------------------------------------------------------

    def _format_portfolio_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Convert PortfolioAgentResponse into a UI-friendly structure.
        """

        portfolio_result = (
            response["responses"]["portfolio"]
        )

        portfolio_payload = self._portfolio_payload(
            portfolio_result
        )

        if not portfolio_payload.get("success", True):

            formatted_response = {
                "success": False,
                "response_type": "portfolio",
                "message": (
                    portfolio_payload.get("message")
                    or "Portfolio analysis could not be completed."
                ),
            }

            return self._with_metadata(
                formatted_response,
                response
            )

        formatted_response = {
            "success": True,
            "response_type": "portfolio",
            "title": "Portfolio Intelligence",
            "sections": [
                {
                    "heading": "Portfolio Analysis",
                    "type": "portfolio",
                    "content": portfolio_payload,
                }
            ],
        }

        return self._with_metadata(
            formatted_response,
            response
        )

    # ---------------------------------------------------------
    # Composite Response
    # ---------------------------------------------------------

    def _format_composite_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Format responses containing Portfolio alongside other agents.

        Section ordering follows the Coordinator's agents_invoked list.
        """

        sections = []

        headings = {
            "policy": "Applicable Policy",
            "customer": "Customer Assessment",
            "portfolio": "Portfolio Intelligence",
        }

        section_types = {
            "policy": "text",
            "customer": "customer",
            "portfolio": "portfolio",
        }

        for agent_name in response.get("agents_invoked", []):

            agent_result = (
                response.get("responses", {})
                .get(agent_name)
            )

            if agent_name == "portfolio":

                content = self._portfolio_payload(
                    agent_result
                )

            else:
                content = agent_result

            sections.append({
                "heading": headings.get(
                    agent_name,
                    agent_name.replace("_", " ").title()
                ),
                "type": section_types.get(
                    agent_name,
                    "text"
                ),
                "content": content,
            })

        formatted_response = {
            "success": True,
            "response_type": "composite",
            "title": "Combined Credit Risk Intelligence Response",
            "sections": sections,
        }

        return self._with_metadata(
            formatted_response,
            response
        )

    # ---------------------------------------------------------
    # Policy + Customer Response
    # ---------------------------------------------------------

    def _format_policy_customer_response(
        self,
        response: Dict[str, Any]
    ) -> Dict[str, Any]:

        formatted_response = {
            "success": True,
            "response_type": "policy_customer",
            "title": "Customer Policy Assessment",
            "sections": [
                {
                    "heading": "Applicable Policy",
                    "type": "text",
                    "content": response["responses"]["policy"],
                },
                {
                    "heading": "Customer Assessment",
                    "type": "customer",
                    "content": response["responses"]["customer"],
                },
            ],
        }

        return self._with_metadata(
            formatted_response,
            response
        )

    # ---------------------------------------------------------
    # Portfolio Payload Conversion
    # ---------------------------------------------------------

    @classmethod
    def _portfolio_payload(
        cls,
        portfolio_response: Any
    ) -> Dict[str, Any]:
        """
        Normalize the PortfolioAgentResponse dataclass into a dictionary.

        Supports the current dataclass contract and dictionary-based
        responses without introducing a dependency on the Agent class.
        """

        if isinstance(portfolio_response, dict):

            return {
                field: portfolio_response.get(field)
                for field in cls.PORTFOLIO_FIELDS
            }

        return {
            field: getattr(
                portfolio_response,
                field,
                None
            )
            for field in cls.PORTFOLIO_FIELDS
        }

    # ---------------------------------------------------------
    # Metadata Preservation
    # ---------------------------------------------------------

    @staticmethod
    def _with_metadata(
        formatted_response: Dict[str, Any],
        original_response: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Preserve Coordinator-owned orchestration metadata.
        """

        formatted_response["agents_invoked"] = (
            original_response.get("agents_invoked", [])
        )

        formatted_response["routing"] = (
            original_response.get("routing")
        )

        return formatted_response
