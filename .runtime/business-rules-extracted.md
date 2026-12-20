# Existing rules

- Issuer and audience configuration are editable in draft (models/trust_registry.py:171, 756).
- Audience values must be exact nonempty strings and unique per issuer; removing the last audience is rejected (models/trust_registry.py:737).
- Token azp is matched against scalar azp and absence controlled by allow_missing_azp (models/trust_registry.py:421).
- Audience records have trust-admin ACL and are excluded from machine RPC (security/ir.model.access.csv, controllers/main.py).
