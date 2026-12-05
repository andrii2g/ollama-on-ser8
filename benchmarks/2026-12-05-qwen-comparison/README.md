# Qwen 3.8 and Qwen 4 on the SER8, 5 December 2026

The paired runs used the same Windows SER8 with a Ryzen 7 8845HS, Radeon 780M, and 64 GB of shared RAM. Ollama was 0.40.21, WSL was stopped, and there was one loaded model at a time. Both models used Vulkan, six CPU threads, batch 256, f16 K/V cache, MTP draft 2, temperature 0, seed 42, and thinking off. A smoke request loaded each configuration before timing its workloads.

Qwen 3.8 used `qwen3.8:27b-mtp-q4_K_M`, manifest `22130167c4c2`, which matches the archived runs. Qwen 4 used `qwen4:35b-a3b-q4_K_M`, manifest `2590105c1e3f`. Both received identical user prompt text. Each model used its native chat template, so prompt token counts differ. The archived measurements used Ollama 0.34.2.

## 8K generation throughput

| Workload | Archived Qwen 3.8 | Fresh Qwen 3.8 | Fresh Qwen 4 | Qwen 4 speedup in the paired run |
| --- | ---: | ---: | ---: | ---: |
| SQL | 7.16 tok/s | 7.10 tok/s | 19.34 tok/s | 2.72× |
| C# | 8.11 tok/s | 8.03 tok/s | 21.68 tok/s | 2.70× |
| Summary | 7.75 tok/s | 7.79 tok/s | 20.45 tok/s | 2.63× |

Each timing request reached the historical 512-token cap. The fresh Qwen 3.8 decode rates were within about 1% of the archived rates. Qwen 4's first answer arrived in 0.88 s, 1.30 s, and 3.34 s for SQL, C#, and summary respectively. Qwen 3.8 took 1.50 s, 2.40 s, and 6.92 s. [Archived MTP report](../2026-09-26/README.md#mtp-comparison) · [Fresh Qwen 3.8 data](qwen38/8k-mtp2/summary.json) · [Fresh Qwen 4 data](qwen4/8k-mtp2/summary.json)

## 32K retrieval

All three runs used the same 760-record document and a 256-token output cap. The two fresh runs used the same 95 °C cutoff and completed without reaching it.

| Metric | Archived Qwen 3.8 | Fresh Qwen 3.8 | Fresh Qwen 4 |
| --- | ---: | ---: | ---: |
| Input tokens | 28,461 | 28,461 | 28,472 |
| First answer | 831.21 s | 504.56 s | 179.31 s |
| Prompt processing | 34.25 tok/s | 56.42 tok/s | 158.86 tok/s |
| Generation | 5.32 tok/s | 5.69 tok/s | 17.40 tok/s |
| Total request | 879.40 s | 549.57 s | 194.04 s |
| Codes retrieved in exact format | 3/3 | 3/3 | 3/3 |
| Lowest available system RAM | 5.02 GiB | 12.36 GiB | 4.97 GiB |

Both fresh runs stayed at 100% reported GPU placement. The runner logs confirmed 66/66 layers for Qwen 3.8 and 42/42 for Qwen 4 across every launch. At 32K, Ollama reported 16.74 GB of GPU allocation for Qwen 3.8 and 22.14 GB for Qwen 4. These are allocations on the shared-memory Radeon 780M. Fresh Qwen 4 reached the first answer 5 minutes 25 seconds sooner and generated at 3.06× the rate of fresh Qwen 3.8. The historical Qwen 3.8 prefill was slower than the fresh run under the older software and session conditions. [Archived 32K result](../2026-09-27-context-v2/32k/long-result.json) · [Fresh Qwen 3.8 data](qwen38/32k-context/summary.json) · [Fresh Qwen 4 data](qwen4/32k-context/summary.json)

## C# correctness at 8K

The fresh runs used the historical frame-reader prompt and a 3,072-token output budget. Both stopped normally before the cap. The archived 512-token run stopped mid-method, so it provides timing for the table above and no complete implementation to score.

| Metric | Fresh Qwen 3.8 | Fresh Qwen 4 |
| --- | --- | --- |
| First answer | 2.43 s | 1.31 s |
| Output tokens | 1,407 | 1,790 |
| Total time | 181.71 s | 89.08 s |
| Compile as submitted | Failed on missing `NetworkStream` import | Failed on missing `NetworkStream` import |
| Diagnostic compile with standard imports | Passed | Failed on two `Span<byte>` arguments where `Memory<byte>` is required |
| Behavior after supplying standard imports | Passed 10 of 11 checks. Accepted malformed UTF-8. | Compilation blocked the checks. |

The evaluator compiled with .NET SDK 10.0.404 and exercised the supplied `NetworkStream` on loopback. The 11 checks cover fragmented reads, EOF and truncation, zero and maximum frame sizes, oversized lengths, malformed UTF-8, cancellation, and leaving the caller's stream open. The trusted reference passed all 11 checks. The diagnostic rerun added standard imports without editing either method body. [Archived C# response](../2026-09-26/SER8-results-20260926-184042-475/CSharp-draft2.json) · [Fresh Qwen 3.8 diagnostics](qwen38/coding/evaluation.json) · [Fresh Qwen 4 diagnostics](qwen4/coding/evaluation.json)

Each fresh workload was measured once. The speed and correctness numbers describe these prompts and settings on the SER8.
