### CapacityLab gate: ❌ failed (run b8d24c72)

- ❌ the generator could not start 16.95% of the planned iterations (1017 dropped): the target was too slow for the load, raise --max-vus only if it was not
- ❌ p95 of all requests 3586 ms is 1792.59% worse than the baseline's 189 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of GET /store/regions (regions) 906 ms is 8783.81% worse than the baseline's 10 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of GET /store/product-categories (categories) 698 ms is 6718.01% worse than the baseline's 10 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of GET /store/products (page) 2688 ms is 1093.58% worse than the baseline's 225 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of POST /store/search (search) 1788 ms is 521.72% worse than the baseline's 288 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of GET /store/products (first) 1101 ms is 866.97% worse than the baseline's 114 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of GET /store/products/{id} (detail) 3964 ms is 1971.81% worse than the baseline's 191 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of POST /store/carts (cart) 11266 ms is 3071% worse than the baseline's 355 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of workflow browse 4130 ms is 1599.49% worse than the baseline's 243 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of workflow product 6402 ms is 1978.41% worse than the baseline's 308 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of workflow search 2572 ms is 754.35% worse than the baseline's 301 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ❌ p95 of workflow cart 17459 ms is 2808.31% worse than the baseline's 600 ms (allowed 20%; run 4e47c06b, pinned baseline)
- ℹ️ run-to-run spread unknown (fewer than 3 comparable runs): every p95 is allowed the same regression

| | Baseline (run 4e47c06b, pinned baseline) | This run | Change |
|---|---|---|---|
| p50 | 4 ms | 805 ms | +22041% |
| p95 | 189 ms | 3586 ms | +1793% |
| p99 | 350 ms | 8774 ms | +2408% |
| Errors | 0.00% | 0.00% | |
| Requests/s | 64.9 | 49.8 | |

[Report](https://api.capacitylab.dev/reports/b8d24c72-2b52-4dcb-96ca-34f248ba2ff3)
