"""Startup check: does content/taxonomy.toml agree with the seeded database?

Mismatches don't stop the server (the DB may not be seeded yet), but they are
logged and shown in GET /api/health as content_warnings, so a typo in a CSV or
in the TOML is found before the demo instead of during it.
"""

from app.core.content import Content, split_key
from app.db.repo import Repo


async def content_warnings(content: Content, repo: Repo) -> list[str]:
    tax, flows = content.taxonomy, content.taxonomy.flows
    warnings: list[str] = []

    for domain, sub in sorted(await repo.used_sub_categories()):
        if not tax.has(domain, sub):
            warnings.append(f"DB uses {domain}.{sub}, which is not in taxonomy.toml")

    referenced = {flows.helpdesk, flows.medical_emergency, flows.schemes.sub_category, flows.hostels.sub_category,
                  flows.specialists.sub_category, *flows.uncapped, *flows.intros, *flows.helplines}
    referenced |= {h.from_ for h in flows.handoffs} | {h.to for h in flows.handoffs}
    for k in sorted(referenced):
        if not tax.has(*split_key(k)):
            warnings.append(f"taxonomy.toml [flows] refers to unknown sub-category {k}")

    for domain, sub_dict in tax.domains.items():
        for sub in sub_dict.sub_categories:
            if not await repo.rules_for(domain, sub):
                warnings.append(f"no routing rule for {domain}.{sub} (the bot will say 'not sure')")

    ids = [*flows.wellbeing_contacts.concern, *flows.wellbeing_contacts.after_safe]
    ids += [i for lst in flows.always_include.values() for i in lst]
    missing = sorted(set(ids) - await repo.existing_contact_ids(ids))
    if missing:
        warnings.append(f"taxonomy.toml [flows] contact ids not in contacts table: {', '.join(missing)}")
    return warnings
