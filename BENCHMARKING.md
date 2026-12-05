# Benchmarking guide

This document contains benchmark execution commands, run controls and output handling. The [root README](README.md) keeps the measured results and recommendations; detailed run-specific results and artifacts remain in the linked reports.

## What the runs measure

The context harness submits a synthetic prompt with retrieval codes near its beginning, middle and end. It saves request/response timing, GPU placement, five-second temperature samples and whole-system available-memory samples. It can run with thinking off, low, medium or high. Thinking trace text is discarded; final answers and aggregate thinking counts/timings are saved. These runs measure latency, resource use and a narrow retrieval condition, not general answer quality.

The thinking matrix uses identical prompts for medium and high within each context size, with scaled input lengths at 16K, 32K, 64K and 128K. It performs eight sequential long requests plus smoke checks, with one model/request at a time. Its 4,096 default `num_predict` cap is shared by thinking and answer.

The harness validates the selected profile's saved context, threads, batch, MTP draft count and temperature before running. It requires local Ollama and pre-created profiles. It does not install models, modify daemon settings or configure power and fan controls.

## Run the Qwen 4 suite

Install `qwen4:35b-a3b-q4_K_M` in local Ollama. Run from the repository root with an idle server. Each command needs a new output directory. The harness sends its settings with the request and unloads Qwen 4 after each invocation.

```powershell
foreach ($draft in 0, 2, 4) {
    python scripts/benchmark-qwen4.py --suite mtp --draft $draft --output "benchmarks/qwen4-mtp$draft"
    if ($LASTEXITCODE -ne 0) { break }
}
python scripts/benchmark-qwen4.py --suite context --contexts 8k 16k 32k --draft 2 --output benchmarks/qwen4-context
python scripts/benchmark-qwen4.py --suite thinking --think off low --draft 2 --output benchmarks/qwen4-thinking
python scripts/benchmark-qwen4.py --suite facts --draft 2 --output benchmarks/qwen4-facts
```

The MTP suite replays the saved SQL, C#, and summary prompts with Qwen 4's chat template, thinking off, and a 512-token output cap. Use the draft setting you want to evaluate for the other suites. The context suite checks retrieval at the beginning, middle, and end of a synthetic document and scores exact line formatting separately. The thinking suite repeats the C# prompt at each selected effort with a shared thinking-and-answer budget of 1,536 tokens. The facts suite checks seven values and types in a JSON object.

Each suite saves its applied context, GPU allocation, prefill speed, generation speed, time to first visible answer, peak GPU temperature, and minimum available system RAM. A short smoke request records load time before each context. Record available RAM and whether WSL is running when comparing sessions. The same temperature, memory, and `STOP` checks described below apply to these runs.

### Run the 64K and 128K Qwen 4 extension

Select the larger contexts explicitly. The retrieval generator uses 1,520 records at 64K and 3,040 at 128K, so the amount of text grows with the context. This run keeps the 32K comparison's 256-token response cap, draft length 2, and 95 °C cutoff. Each context saves its own evidence and can be run independently.

```powershell
foreach ($context in '64k', '128k') {
    python scripts/benchmark-qwen4.py --suite context --contexts $context --draft 2 --retrieval-tokens 256 --max-seconds 7200 --max-gpu-temp 95 --output "benchmarks/qwen4-long/$context"
    if ($LASTEXITCODE -ne 0) { break }
}
```

The successful 128K q8 retry used a separate loopback Ollama instance on port 11435 with `OLLAMA_FLASH_ATTENTION=1` and `OLLAMA_KV_CACHE_TYPE=q8_0`. Use `--port 11435` and a new output directory for that run. The default port remains 11434.

### Run the matched Qwen 3.8 and Qwen 4 comparison

Install both tags in local Ollama. Keep the runtime, GPU backend, and background workload consistent. The comparison uses the original 512-token limit for the three timing prompts, the original 256-token limit for the 32K retrieval prompt, and a separate 3,072-token limit for C# correctness.

```powershell
foreach ($model in 'qwen3.8:27b-mtp-q4_K_M', 'qwen4:35b-a3b-q4_K_M') {
    $name = $model.Split(':')[0]
    $root = "benchmarks/paired-$name"
    python scripts/benchmark-qwen4.py --model $model --suite mtp --draft 2 --output "$root/8k-mtp2"
    if ($LASTEXITCODE -ne 0) { break }
    python scripts/benchmark-qwen4.py --model $model --suite thinking --think off --thinking-tokens 3072 --draft 2 --output "$root/coding"
    if ($LASTEXITCODE -ne 0) { break }
    python scripts/benchmark-qwen4.py --model $model --suite context --contexts 32k --retrieval-tokens 256 --draft 2 --max-seconds 1800 --max-gpu-temp 95 --output "$root/32k-context"
    if ($LASTEXITCODE -ne 0) { break }
}
```

The longer timeout accommodates the historical Qwen 3.8 prefill time. The comparison uses the same temperature cutoff for both 32K runs and records temperatures alongside latency. For the C# check, review each saved answer, compile the code block, and exercise the frame-reading contract before comparing correctness.

## Run the non-thinking context suite

Run from the repository root, against an idle local server with the requested profiles installed. Output must go to a new directory. The normal profile installer creates 8K and 16K; create larger profiles explicitly when needed:

```bash
bash scripts/apply-profiles.sh 32k 64k 128k
```

Then run the default 32K/64K/128K suite:

```bash
python3 scripts/benchmark-context.py --output benchmarks/my-context-run
```

The default suite runs 32K, 64K and 128K with thinking off and a 256-token combined output cap. Select profiles or override the request length as needed:

```bash
python3 scripts/benchmark-context.py --profiles 32k 64k --output benchmarks/my-run
python3 scripts/benchmark-context.py --profiles 64k --records 1505 --think medium \
  --num-predict 4096 --output benchmarks/my-64k-medium
```

Use `python3 scripts/benchmark-context.py --help` for all options. Requests have a default 90-minute time limit. By default, the harness waits at least five minutes before a profile and for GPU temperature below 70 C. It samples temperature every five seconds and cancels an unpaused request at 85 C. Reaching this cancellation threshold does not resume mid-request; prefill would need to be repeated. A `STOP` file in the run output directory requests cancellation. A memory guard also stops a run when available RAM remains below 2 GiB for 30 seconds.

Temperature thresholds are run policies, not hardware safety ratings. The integrated GPU uses shared system memory. Close unrelated GPU/RAM workloads and keep one model/request loaded for comparable runs.

## Run the thinking comparison

The complete four-context matrix is a Windows run that uses Microsoft Sysinternals PsSuspend to preserve an in-progress request if temperature pauses are needed. Download PsSuspend from Microsoft's official [Sysinternals page](https://learn.microsoft.com/en-us/sysinternals/downloads/pssuspend); the executable is not included in this repository.

```powershell
python scripts/benchmark-thinking.py `
  --output benchmarks/my-thinking-run `
  --pause-tool C:\Tools\PsTools\pssuspend64.exe
```

It runs medium and high for each context size, in order, with a 4,096 shared thinking-plus-answer token cap and a 90-minute per-request limit. Scheduled rests are off. The runner pauses at 95 C for at least 60 seconds and resumes after temperature falls below 80 C. No pauses are required when the threshold is not reached. An interrupted matrix can be resumed with `--resume`; it retains completed result folders and continues at the first unfinished case.

For a single context and custom policy, use `benchmark-context.py` directly. For example, a 64K medium request with the same 95/80 C policy is:

```powershell
python scripts/benchmark-context.py --profiles 64k `
  --output benchmarks/my-64k-medium `
  --pause-tool C:\Tools\PsTools\pssuspend64.exe `
  --work-seconds 0 --rest-seconds 60 `
  --cooldown-seconds 0 --max-gpu-temp 95 --resume-below 80 `
  --think medium --num-predict 4096
```

Without `--pause-tool`, hitting the temperature limit cancels the request. With a pause tool, `--work-seconds 0` disables scheduled rests and leaves only temperature-triggered pauses. When scheduled rests are enabled, the harness pauses after the selected work interval. The request and allocated context remain in the runner while suspended; do not use the same Ollama server for unrelated work during a pause.

## Output, evidence and checks

Each run directory contains settings, request/response files, per-request results, placement, memory, temperature and pause records. `summary.json` collects matrix results. The stream file strips `thinking` fields; response JSON and text retain the final answer only. Review saved prompts and responses before publishing any custom run, because prompts can contain private code or documents. The checked-in synthetic run contains no detected secrets.

Test profile and temperature helpers without a live server:

```bash
python3 -m unittest discover -s tests -v
```

Run shell syntax checks from the repository root:

```bash
for script in scripts/*.sh; do
  bash -n "$script" || exit 1
done
```

A passing unit or syntax test does not establish Ollama behavior. Confirm full Vulkan placement, model settings and GPU access on the target host. No Linux SER8 GPU run has been measured for this repository.

## Reports

- [2026-12-05 Qwen 4 Q4 and Q8 coding comparison](benchmarks/2026-12-05-qwen4-q4-q8-coding/README.md)
- [2026-12-05 Qwen 4 context scaling through 128K](benchmarks/2026-12-05-qwen4-long-context/README.md)
- [2026-12-05 matched Qwen 3.8 and Qwen 4 comparison](benchmarks/2026-12-05-qwen-comparison/README.md)
- [2026-12-05 Qwen 4 SER8 benchmark](benchmarks/2026-12-05-qwen4-ser8/README.md)
- [2026-09-26 baseline benchmark report](benchmarks/2026-09-26/README.md)
- [2026-09-27 context results and excluded attempts](benchmarks/2026-09-27-context-results.md)
- [2026-09-28 thinking-enabled comparison](benchmarks/2026-09-28-thinking-multi-context/README.md)
