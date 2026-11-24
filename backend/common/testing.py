# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Universität Osnabrück (virtUOS)

"""Helpers for tests that need real concurrency (use with TransactionTestCase)."""
import threading

from django.db import connection


def run_in_threads(n, fn):
    """Run fn(i) for i in range(n) in n threads started together.

    Returns the results in thread order, or raises the first exception.
    Each thread closes its own database connection when done.
    """
    barrier = threading.Barrier(n)
    results = [None] * n
    errors = [None] * n

    def worker(i):
        try:
            barrier.wait()
            results[i] = fn(i)
        except BaseException as exc:  # noqa: BLE001 - re-raised in the caller
            errors[i] = exc
        finally:
            connection.close()

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for exc in errors:
        if exc is not None:
            raise exc
    return results
