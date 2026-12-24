# Why did 0.750 fail a 0.75 threshold?

Promptfoo printed `Tool Call F1 score 0.750 is below threshold 0.75`. Changing which tools appeared in the trace made the same mathematical score pass. The model never ran during this experiment. The echo provider replayed a recording of each tool list.

同一个 0.75 门槛，两组调用都命中了三个工具，旧版却只让一组通过。修复版应两组都通过。可以用下方样本回放，对照旧版日志查看差异，无需模型密钥。

## Replay the two cases

Save [tool-call-f1.json](https://raw.githubusercontent.com/po-et/po-et/main/notes/tool-call-f1.json) in an empty working directory. With Promptfoo already installed, run the following command there.

```sh
PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1 \
PROMPTFOO_DISABLE_REMOTE_GENERATION=true \
promptfoo eval -c tool-call-f1.json --no-cache --no-write --no-progress-bar
```

Both cases should pass with the fix included in [Promptfoo 0.128.0](https://github.com/promptfoo/promptfoo/releases/tag/0.128.0). The original failure was recorded at [9d994e6](https://github.com/promptfoo/promptfoo/commit/9d994e6532876b42343fe778444d183e983cb7d3).

| Case | Distinct calls | Expected names | Matches | Original result | Fixed result |
| --- | ---: | ---: | ---: | --- | --- |
| extra | 5 | 3 | 3 | Fail | Pass |
| balanced | 4 | 4 | 3 | Pass | Pass |

The first trace adds currency and taxi lookups to a flight, weather and hotel request. The second trace omits the taxi lookup but includes it in the expected set. The assertion compares **sets of tool names**. Repeating a name does not increase the number of matches.

## Check the arithmetic

Run this in a JavaScript console.

```js
for (const [called, expected] of [[5, 3], [4, 4]]) {
  const matches = 3
  const precision = matches / called
  const recall = matches / expected
  const oldScore = 2 * precision * recall / (precision + recall)
  const score = 2 * matches / (called + expected)
  console.log(oldScore, score, score >= 0.75)
}
```

For the first trace, the old calculation produces `0.7499999999999999`. Formatting it to three decimals hides the difference. Computing F1 from counts gives `6 / 8` in both cases. Rounding before comparison would introduce a different bug. A threshold of `0.7500000000000001` should still reject both traces.

**A useful regression test** pairs two inputs with the same mathematical score and different precision and recall. Keep a third test just above the cutoff to catch a too-permissive comparison.

These two inputs come from a six-case CLI check. The full check includes intentionally failing assertions, so inspect the individual verdicts in the job logs.

[Original CLI run](https://github.com/po-et/promptfoo/actions/runs/48999315224) · [Fixed CLI run](https://github.com/po-et/promptfoo/actions/runs/48999572691) · [Upstream PR](https://github.com/promptfoo/promptfoo/pull/13188) · [Released implementation](https://github.com/promptfoo/promptfoo/blob/b6605ddad940b7768fcfae9a18258ca550fbaf2a/src/assertions/toolCallF1.ts)
