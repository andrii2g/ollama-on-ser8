# Qwen 4 on the SER8, 5 December 2026

The test machine was the Ryzen 7 8845HS SER8 with Radeon 780M and 64 GB of shared system memory, running Windows and Ollama 0.40.21. The model was `qwen4:35b-a3b-q4_K_M`, manifest `2590105c1e3f`. Shutting down WSL raised the measured available system RAM from 34.2 GiB to 41.0 GiB before benchmarking.

The runs used six CPU threads, batch 256, f16 K/V cache, seed 42, and temperature 0. Ollama selected the GPU placement. Its runner log recorded 42 of 42 layers offloaded through Vulkan on each of the eight launches. Each suite recorded a smoke request before its measured requests, which used the loaded model. The recorded throughput separates prompt processing from generation. Time to first answer is the interval from request start to the first visible answer token.

## MTP at 8K

| Draft tokens | SQL tok/s | C# tok/s | Summary tok/s |
| ---: | ---: | ---: | ---: |
| [0](8k-mtp0/summary.json) | 18.13 | 18.80 | 19.02 |
| [2](8k-mtp2/summary.json) | **20.20** | **22.33** | **21.69** |
| [4](8k-mtp4/summary.json) | 14.17 | 16.48 | 17.37 |

Draft 2 averaged 21.41 tok/s across the three prompts, compared with 18.65 for draft 0 and 16.01 for draft 4. That is 14.8% higher than draft 0. The prompts came from the [historical SER8 MTP run](../2026-09-26/README.md#mtp-comparison), replayed as user messages with Qwen 4's template. All nine requests reached the 512-token cap. The historical Qwen3.8 draft-2 measurements ranged from 7.16 to 8.11 tok/s. Those used a different model, Ollama release, and prompt wrapper.

The SQL and C# answers ended before completing the requested explanations and implementation. The incident summaries preserved the main impact figures, the confirmed cause, the unconfirmed packet loss hypothesis, and the two action owners. The action sections were incomplete. The capped runs compare generation throughput across draft settings and provide only a partial view of answer quality.

## Context scaling

| Allocated context | Input tokens | Output tokens | First answer | Prompt tok/s | Generation tok/s | Lowest available RAM | Peak GPU temperature |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [8,192](context/8k/retrieval-result.json) | 7,145 | 309 | 35.08 s | 203.92 | 19.43 | 6.77 GiB | 61 °C |
| [16,384](context/16k/retrieval-result.json) | 14,255 | 304 | 73.96 s | 192.88 | 18.51 | 6.86 GiB | 66 °C |
| [32,768](context/32k/retrieval-result.json) | 28,472 | 273 | 169.03 s | 168.53 | 18.65 | 6.21 GiB | 67 °C |

Ollama reported 100% GPU placement at all three contexts. Every run found all three verification codes and completed within its allocated context. The 8K answer returned the correct codes on one line. The 16K and 32K answers used the three requested lines. Generation stayed close to 19 tok/s. Processing the longer prompt accounted for the increase in time to first answer. [Context summary](context/summary.json)

## Structured output and C#

The fact-extraction answer was valid JSON with exactly the seven requested keys. All seven values and types matched. It finished in 4.71 seconds and generated 78 tokens. [Facts summary](facts/summary.json)

| C# thinking level | First visible answer | Total time | Result |
| --- | ---: | ---: | --- |
| [Off](thinking/8k/csharp-off-response.txt) | 1.27 s | 69.94 s | Returned a method and part of its explanation. The method failed to compile. |
| [Low](thinking/8k/csharp-low-response.txt) | 65.98 s | 78.93 s | Returned a signature and part of the contract before the token budget ran out. |

Both requests consumed the 1,536-token budget, which includes reasoning tokens. The .NET 10 compiler found a missing `System.Net.Sockets` import in the thinking-off snippet. Supplying that import exposed two `ReadAsync` calls passing `Span<byte>` where `Memory<byte>` is required. The snippet also assumed that `Encoding.UTF8` throws on malformed input, although it uses replacement fallback. [Thinking summary](thinking/summary.json) · [Compiler diagnostics](thinking/csharp-compile.json) · [UTF-8 fallback documentation](https://learn.microsoft.com/en-us/dotnet/api/system.text.encoding.utf8)

Each configuration was measured once. The coding result shows how this workload behaved under the selected output budget. The smoke checks, retrieval answers, and JSON exercise cover the saved synthetic workloads.
