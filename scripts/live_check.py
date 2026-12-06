"""One live check of test case quality with the real AI. Uses ONE Gemini request and a temporary database.

Run from the project folder:   python -m scripts.live_check

The analysis, plan and scenarios are made from prepared answers (no AI request), so the only real request is the
one that writes the test cases. Your own data is not touched. The result is written to outputs/live-check.md,
which Git ignores. The API key is read from .env and is never printed or written.
"""

import sys
from pathlib import Path

from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from backend.app import models  # noqa: F401  (registers the tables)
from backend.app.agents.qa_plan import SECTIONS
from backend.app.ai.base import AIError
from backend.app.ai.factory import get_provider
from backend.app.ai.fake import FakeProvider
from backend.app.db.session import enable_foreign_keys
from backend.app.models import RequirementFile
from backend.app.schemas.project import ProjectCreate
from backend.app.services import analysis, clarifications, projects, scenarios, test_cases, test_plans

SPEC = """Apex Checkout requirements (sample)

CHK-01 As a shopper, I can add products to my shopping cart and change the quantity (1 to 10 per product).
CHK-02 As a shopper, I can pay by Visa or Mastercard. A declined card shows an error and keeps the cart.
CHK-03 As a shopper, I get an order confirmation email within 5 minutes of a successful payment.
"""


def requirement(key, module, title, description, quote):
    return {"key": key, "module": module, "title": title, "description": description, "type": "Functional",
            "status": "Confirmed", "source": "spec.txt", "quote": quote}  # fmt: skip


ANALYSIS = {
    "objective": "Let shoppers buy products.", "summary": "Cart, payment and confirmation.", "functions": [],
    "requirements": [
        requirement("R1", "Cart", "Manage the cart", "Add products and set a quantity from 1 to 10.",
                    "I can add products to my shopping cart and change the quantity (1 to 10 per product)."),
        requirement("R2", "Payment", "Pay by card", "Visa and Mastercard. A declined card shows an error.",
                    "A declined card shows an error and keeps the cart."),
        requirement("R3", "Orders", "Confirmation email", "An email arrives within 5 minutes of payment.",
                    "I get an order confirmation email within 5 minutes of a successful payment."),
    ],
    "missing": [], "vague": [], "conflicts": [], "edge_cases": [], "questions": [],
}  # fmt: skip


def scenario(codes, module, title, kind="Positive"):
    return {"requirement_codes": codes, "module": module, "title": title, "description": "", "type": kind,
            "priority": "High"}  # fmt: skip


SCENARIOS = {
    "scenarios": [
        scenario(["REQ-001"], "Cart", "Verify a shopper can add a product and set the quantity"),
        scenario(["REQ-001"], "Cart", "Verify the quantity limits of 1 and 10", "Boundary"),
        scenario(["REQ-002"], "Payment", "Verify payment with a Visa or Mastercard card"),
        scenario(["REQ-002"], "Payment", "Verify a declined card shows an error and keeps the cart", "Negative"),
        scenario(["REQ-003"], "Orders", "Verify the confirmation email arrives within 5 minutes"),
    ]
}


def main() -> int:
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    enable_foreign_keys(engine)
    SQLModel.metadata.create_all(engine)
    try:
        provider = get_provider()
    except AIError as error:
        print(f"Cannot start: {error}")
        return 1

    with Session(engine) as session:
        project = projects.create_project(session, ProjectCreate(name="Live check"))
        session.add(RequirementFile(project_id=project.id, filename="spec.txt", file_type="TXT", size_bytes=len(SPEC),
                                    stored_name="spec.txt", extracted_text=SPEC))  # fmt: skip
        session.commit()
        analysis.run_analysis(session, project.id, FakeProvider(answer=ANALYSIS))
        clarifications.approve(session, project.id)
        test_plans.generate(session, project.id, FakeProvider(answer={key: f"{title}." for key, title, _ in SECTIONS}))
        test_plans.approve(session, project.id)
        scenarios.generate(session, project.id, FakeProvider(answer=SCENARIOS))
        scenarios.approve(session, project.id)

        print(f"Asking {getattr(provider, 'model', 'the AI')} for test cases (one request) ...")
        try:
            case_set = test_cases.generate(session, project.id, provider)
        except AIError as error:
            print(f"The AI request failed: {error}")  # AIError messages never contain the key
            return 1
        details = test_cases.describe(session, case_set)

    lines = [f"# Live check: {len(details['test_cases'])} test cases from {getattr(provider, 'model', '')}\n"]
    for case in details["test_cases"]:
        steps = case["steps"] if isinstance(case["steps"], str) else "\n".join(case["steps"])
        priority = getattr(case["priority"], "value", case["priority"])
        lines.append(
            f"## {case['code']} · {case['title']}  (tests {case['scenario']['code']}, {priority})\n"
            f"- Preconditions: {case['preconditions']}\n- Test data: {case['test_data']}\n"
            f"- Steps:\n{steps}\n- Expected: {case['expected_result']}\n"
        )
    if details["warnings"]:
        lines.append("## Warnings\n" + "\n".join(f"- {w}" for w in details["warnings"]))
    Path("outputs").mkdir(exist_ok=True)
    Path("outputs/live-check.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Done: {len(details['test_cases'])} test cases. Open outputs\\live-check.md to read them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
