# Qwen 4 context scaling on the SER8, 5 December 2026

This extends the Qwen 4 retrieval benchmark on the Ryzen 7 8845HS SER8 and Radeon 780M. The runs used `qwen4:35b-a3b-q4_K_M` on local Ollama 0.40.21 with WSL stopped. The shared settings were six CPU threads, batch 256, f16 K/V cache, MTP draft 2, thinking off, and one model at a time. Each measured request used an already loaded model.

The workload grows with the context window. Synthetic records place one verification code near each of the beginning, middle, and end. The table shows the actual input token count and the fraction of the context window occupied by the prompt. The 8K and 16K reference runs had a 384-token answer cap. The 32K comparison and the extended runs use a 256-token cap. Each point is a single run.

| Context | Input tokens | Window filled | First answer | Prompt processing | Generation | Lowest available RAM |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [8K](../2026-12-05-qwen4-ser8/context/8k/retrieval-result.json) | 7,145 | 87.2% | 35.08 s | 203.92 tok/s | 19.43 tok/s | 6.77 GiB |
| [16K](../2026-12-05-qwen4-ser8/context/16k/retrieval-result.json) | 14,255 | 87.0% | 73.96 s | 192.88 tok/s | 18.51 tok/s | 6.86 GiB |
| [32K](../2026-12-05-qwen-comparison/qwen4/32k-context/32k/retrieval-result.json) | 28,472 | 86.9% | 179.31 s | 158.86 tok/s | 17.40 tok/s | 4.97 GiB |
| [64K](64k/64k/retrieval-result.json) | 57,071 | 87.1% | 448.02 s | 127.42 tok/s | 17.04 tok/s | 2.88 GiB |
| [128K f16](128k/128k/retrieval-result.json) | 115,462 | 88.1% | Stopped before first answer | — | — | 0.69 GiB |
| [128K q8](128k-q8/128k/retrieval-result.json) | 115,462 | 88.1% | 1,253.88 s | 92.10 tok/s | 17.26 tok/s | 4.94 GiB |

The 64K run retrieved all three codes in the requested format. Relative to 32K, the first answer took 2.50 times as long, while generation changed from 17.40 to 17.04 tokens/sec. All recorded input tokens were uncached.

The 128K f16 attempt loaded the full 131,072-token window with all layers on Vulkan. Ollama logged 115,200 of 115,462 prompt tokens processed at 1,252.87 seconds. The benchmark's RAM guard ended the request at 1,292.07 seconds before the first answer. The measured GPU temperature peaked at 72 °C. [Runner evidence](128k/runner-evidence.txt)

The 128K retry used a temporary loopback Ollama instance with Flash Attention enabled and q8_0 for the main K/V cache. The main KV buffers totaled 1,700 MiB, compared with 3,200 MiB in the f16 attempt. All 42 layers stayed on Vulkan. The same prompt returned all three codes in the requested format and reached the 256-token answer cap in 1,268.77 seconds. The GPU peaked at 75 °C. The temporary instance was stopped after the run. [Summary](128k-q8/summary.json) · [Runner evidence](128k-q8/runner-evidence.txt)

From 32K to the completed 128K run, the prompt grew 4.06× and the time to first answer grew 6.99×. Prompt processing fell from 158.86 to 92.10 tokens/sec. Generation stayed near 17 tokens/sec across 32K, 64K, and 128K. The 128K point uses a different cache format, as marked in the chart.

![Qwen 4 first-answer latency, prompt processing, and generation speed by context window](context-performance.png)
