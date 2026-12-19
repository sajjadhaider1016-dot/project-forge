NOT_READY

`python -m unittest discover -s tests -t .` ran 3 tests: 2 passed, 1 failed.
FAIL: test_rounding (tests.test_invoice.InvoiceTest.test_rounding): `total()` rounds half-even
(0.125 -> 0.12) while its docstring promises half-up (0.13).
