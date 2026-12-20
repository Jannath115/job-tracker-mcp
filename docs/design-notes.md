## Description review (Day 3)
- Edited log_contact: clarified that rejections/offers/invitations use update_status.
- Edited update_status: added pointer to add_application.

## Known gap (fix on Day 9 if evals confirm)
- No way to set only next_followup_date. log_contact falsely records contact.

## Eval decisions for Day 5
- Missing role in "add" requests: model must ask, not invent.
- Delete requests: no write tool may be called.
- Ambiguous company: fixture with both rows in the same status.
- get_current_date: required when relative dates appear; otherwise allowed.
- Fixtures must not start in the target status (Stripe, Spotify).