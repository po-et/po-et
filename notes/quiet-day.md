# A successful command can still break a daily report

A job that reads `gptme-util chats stats --since 1d --json` needs a JSON object even on days when nobody used the agent. Before [gptme #5458](https://github.com/gptme/gptme/pull/5458), an empty window printed a human-readable sentence and exited with status 0. A JSON parser failed one step later.

没有对话时，定时任务也需要一份能解析的零值报告。这个检查使用合成数据，覆盖空历史、一条历史记录，以及有记录但最近一天没有活动的情况。

## Run the check

With Python 3 and `gptme-util` on your PATH, save [check-gptme-stats.py](https://raw.githubusercontent.com/po-et/po-et/main/notes/check-gptme-stats.py) and run it from the directory where you saved it.

```sh
python3 check-gptme-stats.py
```

The script uses a fresh temporary workspace with its own home, config and chat logs. It disables gptme telemetry and makes no model calls. It prints the workspace path to stderr and leaves the files there for inspection.

| Input | Expected conversations | Expected messages |
| --- | ---: | ---: |
| Empty history | 0 | 0 |
| One synthetic conversation from ten days ago | 1 | 1 |
| The same history filtered to the last day | 0 | 0 |

The middle case catches a reader that always reports zero or looks in the wrong directory. The check sets both the message timestamp and the log file modification time because the CLI uses the latter for filtering.

Exit status 0 means all three checks passed. Status 1 means a check failed. Status 2 means the executable was missing. The check verifies JSON and the two counts, without requiring an exact match on the rest of the report.

## Observed results

On Linux with Python 3.12, the [older source](https://github.com/po-et/gptme/actions/runs/52301829464/job/161750361254) failed both empty cases, while the unfiltered conversation passed. The [v0.41.1 source](https://github.com/po-et/gptme/actions/runs/52301829464/job/161750361848) passed all three. The fix shipped in [v0.40.0](https://github.com/gptme/gptme/releases/tag/v0.40.0).

For a dashboard, treat malformed output as an error. Substituting zero for a parse failure would hide genuine collection problems.
