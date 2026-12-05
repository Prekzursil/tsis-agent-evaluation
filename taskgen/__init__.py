"""Compositional task generator for the dual-control store domain ``ecommerce4``.

The package holds the whole domain as plain, harness-free Python:

* ``model``     - the shape of the two databases (store and shopping app);
* ``rules``     - the store's rules, including the oracles for VAT, coupons and returns;
* ``desk``      - the support agent's tools;
* ``shopper``   - the customer's tools in the shopping app;
* ``registry``  - the tool tables and the two dispatchers;
* ``world``     - the consistent starting world;
* ``issues``    - the atomic subtasks ``({f_init}, {f_sol}, {f_assert})``;
* ``generator`` - composition and the solvability check;
* ``policy``    - the policy document, rendered from the store's data;
* ``cli``       - ``python -m taskgen``: write or check the generated domain files.

The tau2 harness side lives in ``tau2-bench/poc/ecommerce4`` and wraps this
package; it adds no rule of its own.
"""

__version__ = "1.0.0"
