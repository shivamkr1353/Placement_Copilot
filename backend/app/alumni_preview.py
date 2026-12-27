"""Interactive, local R4 preview. Never redirect the session to a log file."""

import asyncio
import os
import sys

from app.alumni import Budget, PublicTerms, draft, research


async def preview():
    print("Enter only public job terms. Exclude names, IDs and private details.")
    try:
        terms = PublicTerms(
            college=input("College > "),
            employer=input("Employer > "),
            role=input("Designation > "),
        )
    except ValueError:
        print(
            "Check each term. Use 1–64 characters without email addresses or URLs. Run again to retry."
        )
        return
    print("Review the prefilled LinkedIn searches. Open either link manually.")
    for kind in ("people", "posts"):
        print(kind, terms.link(kind))
    key = os.getenv("BRAVE_SEARCH_API_KEY")
    model = os.getenv("OPENAI_API_KEY")
    try:
        cost = int(os.getenv("ALUMNI_SEARCH_CENTS", "0"))
        revision = int(os.getenv("ALUMNI_REVISION_CENTS", "0")) if model else 1
    except ValueError:
        cost = revision = 0
    if key and min(cost, revision) > 0:
        print(
            "Brave receives the three public terms. Budget is 5 cents at configured rates."
        )
        if model:
            print("OpenAI may receive only the designation to suggest a synonym.")
        if input("Type SEARCH to approve, or Enter to skip > ") == "SEARCH":
            report = await research(
                terms, search_key=key, model_key=model, budget=Budget(cost, revision)
            )
            for kind, section in report.items():
                print(kind, section.status)
                for lead in section.leads:
                    print(
                        lead.label, lead.url, *lead.reasons, lead.employment, sep="\n"
                    )
    else:
        print("API evidence unavailable. Use the links above.")
    while True:
        context = input(
            "Optional draft · enter an approved introduction or Enter to exit > "
        )
        if not context:
            return
        try:
            print(draft(terms, context))
            print("Review and edit on LinkedIn. Nothing has been sent.")
        except ValueError as error:
            print(error)


if __name__ == "__main__":
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        sys.exit("Use a private interactive terminal without output redirection.")
    try:
        asyncio.run(preview())
    except (KeyboardInterrupt, EOFError):
        print("Preview closed.")
