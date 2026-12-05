#!/usr/bin/env python3
"""Run the SER8's existing benchmark workloads against local Qwen models."""

import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path
import re
import sys


ROOT = Path(__file__).resolve().parent.parent
MODEL = 'qwen4:35b-a3b-q4_K_M'
MODELS = (MODEL, 'qwen3.8:27b-mtp-q4_K_M')
DEFAULT_THINKING_TOKENS = 1536
DEFAULT_RETRIEVAL_TOKENS = 384
DEFAULT_CONTEXTS = ('8k', '16k', '32k')
MTP_SETTINGS = ROOT / 'benchmarks/2026-09-26/SER8-results-20260926-184042-475/settings.json'
FACTS_PROMPT = ROOT / 'benchmarks/2026-09-26/SER8-quants-20260926-221535-911/Facts-prompt.txt'
FACTS = {
    'failed_requests': 840,
    'affected_product_ids': 20,
    'packet_loss_confirmed': False,
    'data_loss_confirmed': False,
    'coalescing_owner': 'Mira',
    'jitter_owner': 'Oleh',
    'changes_load_tested': False,
}
# The existing CLI has a hyphenated filename.
spec = importlib.util.spec_from_file_location('benchmark_context', Path(__file__).with_name('benchmark-context.py'))
context_benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(context_benchmark)

CONTEXTS = {'8k': 8192, **context_benchmark.CONTEXTS}
RECORDS = {'8k': 190, **context_benchmark.RECORDS}


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def check_retrieval(result, answer, codes):
    result['retrieval'] = {
        key: bool(re.search(rf'\b{key}\s*=\s*{re.escape(value)}(?![\w-])', answer))
        for key, value in codes.items()
    }
    result['retrieval_exact_line_format'] = answer.splitlines()[:len(codes)] == [
        f'{key}={value}' for key, value in codes.items()
    ]


def check_facts(result, answer):
    try:
        data = json.loads(answer)
    except ValueError:
        data = None
    result['valid_json_object'] = isinstance(data, dict)
    if result['valid_json_object']:
        result['fact_checks'] = {
            key: type(data.get(key)) is type(value) and data[key] == value
            for key, value in FACTS.items()
        }
        result['exact_json_keys'] = data.keys() == FACTS.keys()


def test_cases(suite, profile, thinking_levels, thinking_tokens, retrieval_tokens):
    if suite == 'context':
        text, codes = context_benchmark.prompt(profile, RECORDS[profile])
        return [('retrieval', text, False, retrieval_tokens, codes)]
    if suite == 'facts':
        chatml = FACTS_PROMPT.read_text(encoding='utf-8-sig')
        user_prompt = chatml.split('<|im_start|>user', 1)[1].split('<|im_end|>', 1)[0].strip()
        return [('facts', user_prompt, False, 256, None)]
    history = json.loads(MTP_SETTINGS.read_text(encoding='utf-8-sig'))
    if suite == 'thinking':
        text = next(case['Prompt'] for case in history['Cases'] if case['Name'] == 'CSharp')
        return [(f'csharp-{level}', text, False if level == 'off' else level, thinking_tokens, None)
                for level in thinking_levels]
    return [(case['Name'].lower(), case['Prompt'], False, 512, None) for case in history['Cases']]


def run_case(model, output, profile, case, options, max_seconds, max_gpu_temp, *, port=context_benchmark.DEFAULT_PORT):
    label, text, think, output_limit, codes = case
    directory = output / profile
    body = {
        'model': model, 'think': think, 'stream': True, 'keep_alive': '15m', 'prompt': text,
        'options': {**options, 'num_ctx': CONTEXTS[profile], 'num_predict': output_limit},
    }
    result, answer = context_benchmark.request_run(directory, label, body, max_seconds, max_gpu_temp, port=port)
    placement = context_benchmark.api('/api/ps', port=port)
    context_benchmark.save(directory / f'{label}-placement.json', placement)
    loaded = next((entry for entry in placement['models'] if entry['name'] == model), {})
    result.update({
        'profile': profile, 'case': label, 'think': think, 'requested_context': CONTEXTS[profile],
        'applied_context': loaded.get('context_length'), 'loaded_bytes': loaded.get('size'),
        'gpu_bytes': loaded.get('size_vram'), 'draft_num_predict': options['draft_num_predict'],
        'output_limit': output_limit,
    })
    if not result['error'] and result['applied_context'] != CONTEXTS[profile]:
        result['error'] = 'requested context was not allocated'
    if result.get('prefill_sec') and result.get('prompt_eval_count') is not None:
        uncached = result['prompt_eval_count'] - (result.get('prompt_eval_cached_count') or 0)
        result['prefill_tok_sec'] = uncached / result['prefill_sec']
    if not result['error']:
        if label == 'smoke':
            result['ready_answer_exact'] = answer.strip() == 'READY'
        if codes:
            check_retrieval(result, answer, codes)
            result['input_plus_output_within_context'] = (
                result['prompt_eval_count'] + result['eval_count'] <= CONTEXTS[profile]
            )
        if label == 'facts':
            check_facts(result, answer)
    context_benchmark.save(directory / f'{label}-result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model', choices=MODELS, default=MODEL, help=f'Installed model (default: {MODEL})')
    parser.add_argument('--suite', choices=('mtp', 'context', 'thinking', 'facts'), default='mtp')
    parser.add_argument('--output', type=Path, required=True, help='New directory for run evidence')
    parser.add_argument('--port', type=int, default=context_benchmark.DEFAULT_PORT,
                        help=f'Loopback Ollama port (default: {context_benchmark.DEFAULT_PORT})')
    parser.add_argument('--draft', type=int, choices=(0, 2, 4), default=2)
    parser.add_argument('--contexts', nargs='+', choices=CONTEXTS,
                        help=f'Context suite sizes (default: {" ".join(DEFAULT_CONTEXTS)})')
    parser.add_argument('--think', nargs='+', choices=('off', 'low'), help='Thinking suite levels (default: off low)')
    parser.add_argument('--thinking-tokens', type=int,
                        help=f'Thinking suite output token budget (default: {DEFAULT_THINKING_TOKENS})')
    parser.add_argument('--retrieval-tokens', type=int,
                        help=f'Context suite output token budget (default: {DEFAULT_RETRIEVAL_TOKENS})')
    parser.add_argument('--max-seconds', type=int, default=600, help='Timeout per request in seconds')
    parser.add_argument('--max-gpu-temp', type=float, default=85, help='Cancel a request at this GPU temperature in C')
    args = parser.parse_args()
    if args.output.exists():
        parser.error('output directory must be new to preserve previous results')
    if args.contexts and (args.suite != 'context' or len(set(args.contexts)) != len(args.contexts)):
        parser.error('--contexts is for the context suite and must list each size once')
    if args.think and (args.suite != 'thinking' or len(set(args.think)) != len(args.think)):
        parser.error('--think is for the thinking suite and must list each level once')
    if args.thinking_tokens is not None and (args.suite != 'thinking' or args.thinking_tokens <= 0):
        parser.error('--thinking-tokens must be positive and is only for the thinking suite')
    if args.retrieval_tokens is not None and (args.suite != 'context' or args.retrieval_tokens <= 0):
        parser.error('--retrieval-tokens must be positive and is only for the context suite')
    if args.max_seconds <= 0 or not 0 < args.max_gpu_temp:
        parser.error('time and temperature limits must be positive')
    if not 1 <= args.port <= 65535:
        parser.error('--port must be between 1 and 65535')

    version = context_benchmark.api('/api/version', port=args.port)['version']
    installed = next((model for model in context_benchmark.api('/api/tags', port=args.port)['models']
                      if model['name'] == args.model), None)
    if installed is None:
        parser.error(f'{args.model} must be installed on the local Ollama server')
    originally_loaded = context_benchmark.api('/api/ps', port=args.port)['models']
    if any(model['name'] != args.model for model in originally_loaded):
        parser.error('finish other requests and unload other models before benchmarking')
    if context_benchmark.gpu_temperature() is None:
        parser.error('GPU temperature sensor unavailable; cannot run guarded test')

    profiles = (args.contexts or DEFAULT_CONTEXTS) if args.suite == 'context' else ['8k']
    thinking_tokens = args.thinking_tokens or DEFAULT_THINKING_TOKENS
    retrieval_tokens = args.retrieval_tokens or DEFAULT_RETRIEVAL_TOKENS
    cases = {
        size: test_cases(args.suite, size, args.think or ['off', 'low'], thinking_tokens, retrieval_tokens)
        for size in profiles
    }
    options = {'num_thread': 6, 'num_batch': 256, 'seed': 42, 'temperature': 0,
               'draft_num_predict': args.draft}
    settings = {
        'suite': args.suite, 'started_utc': now(), 'ollama': version, 'ollama_port': args.port, 'model': installed,
        'loaded_at_start': originally_loaded, 'memory_before': context_benchmark.memory(),
        'contexts': {size: CONTEXTS[size] for size in profiles}, 'options': options,
        'max_seconds': args.max_seconds, 'max_gpu_temp_c': args.max_gpu_temp,
    }
    if args.suite == 'context':
        settings['records'] = {size: RECORDS[size] for size in profiles}
        settings['retrieval_tokens'] = retrieval_tokens
    else:
        settings['prompt_source'] = (FACTS_PROMPT if args.suite == 'facts' else MTP_SETTINGS).relative_to(ROOT).as_posix()
    if args.suite == 'thinking':
        settings['thinking_tokens'] = thinking_tokens

    args.output.mkdir(parents=True)
    context_benchmark.save(args.output / 'settings.json', settings)
    summary = {**settings, 'results': []}
    summary_path = args.output / 'summary.json'
    context_benchmark.save(summary_path, summary)
    smoke = ('smoke', 'Reply with exactly READY.', False, 16, None)
    attempted_request = False
    try:
        for profile in profiles:
            (args.output / profile).mkdir()
            for case in [smoke, *cases[profile]]:
                if (args.output / 'STOP').exists():
                    raise RuntimeError('STOP file requested cancellation')
                attempted_request = True
                result = run_case(args.model, args.output, profile, case, options, args.max_seconds, args.max_gpu_temp,
                                  port=args.port)
                summary['results'].append(result)
                context_benchmark.save(summary_path, summary)
                if result['error']:
                    raise RuntimeError(f'{profile}/{result["case"]}: {result["error"]}')
    except Exception as exc:
        summary['error'] = str(exc)
        print(f'Benchmark stopped: {exc}', file=sys.stderr)
    finally:
        if attempted_request:
            try:
                context_benchmark.api('/api/generate', {'model': args.model, 'keep_alive': 0}, port=args.port)
            except Exception as exc:
                summary['unload_error'] = str(exc)
                print(f'Unload failed: {exc}', file=sys.stderr)
        summary['finished_utc'] = now()
        context_benchmark.save(summary_path, summary)
        print(f'Summary saved to {summary_path}', flush=True)
    return 1 if 'error' in summary or 'unload_error' in summary else 0


if __name__ == '__main__':
    sys.exit(main())
