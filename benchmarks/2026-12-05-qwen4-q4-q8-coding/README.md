# Qwen 4 Q4 and Q8 coding comparison on the SER8

The 5 December 2026 comparison ran on Windows 11 with Ollama 0.40.21, Radeon 780M Vulkan, and WSL stopped. C: had 88.51 GiB available before the pull. Ollama verified and installed the 63,193,491,359-byte `jetelain/Qwen4-35B-A3B:q8` package (manifest `5f8b8069a1c7`). The baseline was `qwen4:35b-a3b-q4_K_M` (manifest `2590105c1e3f`). These are two packaged variants of Qwen 4. The community Q8 package uses Unsloth `UD-Q8_K_XL` weights and a `Q8_0` embedding table. [Q8 package](https://ollama.com/jetelain/Qwen4-35B-A3B)

## Coding quality and speed

Both completed runs used 8,192 tokens of allocated context, a 3,072-token output cap, six CPU threads, batch 256, MTP draft 2, f16 KV cache, temperature 0, seed 42, and thinking off. Each case ran once on a warm model. The same prompt text and sampling settings were sent to both packages. The prompts contained 130–228 tokens and had zero cached tokens. Q8 used an eight-layer GPU cap and ran SQL, Python, then C#. Q4 used automatic placement and ran C#, Python, then SQL.

| Task | Q4 quality | Q8 quality | Q4 generation | Q8 generation | Q4 total | Q8 total |
|---|---|---|---:|---:|---:|---:|
| C# frame reader | Failed compilation | Failed compilation | 21.45 tok/s | 8.70 tok/s | 84.80 s | 208.34 s |
| Python interval subtraction | 7/10 checks, four code blocks | 10/10 checks, one code block | 23.57 tok/s | 9.99 tok/s | 100.05 s | 31.17 s |
| SQLite customer totals | 7/7 checks | 7/7 checks | 23.68 tok/s | 9.09 tok/s | 16.52 s | 50.38 s |

Both C# answers omitted `System.Net.Sockets`. With common imports supplied, the Q4 code still passed `Span<byte>` to `NetworkStream.ReadAsync` where `Memory<byte>` was required in two places. Q8 had the same error in one place. Both compile failures blocked the 11 loopback behavior checks. The Q4 output matched the [earlier Q4 answer](../2026-12-05-qwen-comparison/qwen4/coding/8k/csharp-off-response.txt) byte for byte. [Q4 diagnostics](q4/csharp-frame-reader-standard-imports.json) · [Q8 diagnostics](q8-gpu8/csharp-frame-reader-standard-imports.json)

For Python and SQL, the final fenced implementation was used for functional grading. Formatting was checked separately against the requested single fenced block. The Python checks include nine fixed cases and a group of 96 seeded cases. Q4's final code mishandled blackouts that span multiple availability intervals. Q8 passed every check and produced 239 tokens compared with Q4's 2,323, so the Q8 Python answer finished sooner despite its lower generation rate. The SQL checks include six fixed cases and a group of 20 seeded cases. [Q4 Python checks](q4/python-subtract-blackouts-evaluation.json) · [Q8 Python checks](q8-gpu8/python-subtract-blackouts-evaluation.json) · [Q4 SQL checks](q4/sql-customer-orders-evaluation.json) · [Q8 SQL checks](q8-gpu8/sql-customer-orders-evaluation.json)

## GPU placement and memory

| Run | Vulkan layers | Reported GPU allocation | Lowest available RAM | Outcome |
|---|---:|---:|---:|---|
| Q4 automatic | 42/42 | 20.60 GiB | 3.64 GiB | All prompts completed |
| Q8 automatic | 42/42 assigned, 10 with CPU overflow | — | 0.17 GiB | Stopped during warm-up |
| Q8 `num_gpu=16` | 16/42 | 14.73 GiB | 1.40 GiB | Warm-up passed, stopped during C# |
| Q8 `num_gpu=8` | 8/42 | 7.70 GiB | 5.58 GiB | All prompts completed |

The guard cancels a request after 30 seconds below 2 GiB of available system RAM. The runner used `mmap` and confirmed on-demand reads of the embedding table in every attempt. GPU allocation comes from Ollama's placement endpoint and uses the SER8's shared RAM. The process unloaded each model when its run ended. [Runner log](runner-evidence.txt) · [Q4 timings](q4/summary.json) · [Q8 automatic attempt](q8/summary.json) · [Q8 16-layer attempt](q8-gpu16/summary.json) · [Q8 8-layer timings](q8-gpu8/summary.json)

Q4 generated 2.4–2.6 times as fast across the three measured tasks. Q8 passed the Python task that Q4 missed. Both passed SQL and both failed C# compilation. These results compare the two packages at the GPU placements that completed on this SER8.

## Q8 retest after closing Chrome

The automatic-placement retry sent the exact original 8K warm-up request. It started with 48.25 GiB available, up from 46.86 GiB in the original run. Ollama again assigned 42 of 42 layers to Vulkan and logged a 30,328.77 MiB Vulkan model buffer. Available system RAM fell to 0.08 GiB and the guard canceled warm-up after 160.00 seconds, before the first token. In the original attempt, the lowest reading was 0.17 GiB. [Automatic retry summary](q8-chrome-closed-auto/summary.json) · [RAM samples](q8-chrome-closed-auto/8k/smoke-memory.json)

The eight-layer retest matched the original Q8 package and request settings. It ran warm-up, SQL, Python and C# in the same order with an 8,192-token context, `f16` KV cache and MTP draft 2. Vulkan offloaded 8 of 42 layers and Ollama reported 7.70 GiB of GPU allocation. Available system RAM started at 50.50 GiB and reached a low of 7.29 GiB, compared with 47.91 GiB and 5.58 GiB in the original eight-layer run. [Eight-layer retest summary](q8-chrome-closed-gpu8/summary.json) · [C# RAM samples](q8-chrome-closed-gpu8/8k/csharp-frame-reader-memory.json)

| Task | First answer | Generation | Total | Correctness |
|---|---:|---:|---:|---|
| SQLite customer totals | 11.59 s | 9.41 tok/s | 48.77 s | [7/7 checks](q8-chrome-closed-gpu8/sql-customer-orders-evaluation.json) |
| Python interval subtraction | 7.24 s | 10.05 tok/s | 31.02 s | [10/10 checks](q8-chrome-closed-gpu8/python-subtract-blackouts-evaluation.json) |
| C# frame reader | 6.00 s | 8.69 tok/s | 208.51 s | [Compilation failed](q8-chrome-closed-gpu8/csharp-frame-reader-standard-imports.json) |

All three responses completed and matched the original Q8 generated text exactly. The graders reproduced the original Python and SQL scores. C# compilation failed on the missing `NetworkStream` import and still failed after adding common imports because one `ReadAsync` call passed `Span<byte>` where `Memory<byte>` was required. That blocked the 11 behavior checks. [Response hashes](q8-chrome-closed-gpu8/response-comparison.json) · [C# compile diagnostics as submitted](q8-chrome-closed-gpu8/csharp-frame-reader-as-submitted.json)
