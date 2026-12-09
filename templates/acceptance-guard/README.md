# 验收守卫模板（acceptance-guard）

给任意仓库加一道硬门禁：实现阶段谁都不许改 `acceptance/` 下的验收测试，只有以 `ACCEPTANCE_UNLOCK=1` 启动的隔离会话能写。

## 接入（复制到目标仓库根目录）

```bash
cp -R <two-touch-repo>/templates/acceptance-guard/.claude <仓库根>/
cp -R <two-touch-repo>/templates/acceptance-guard/.pi      <仓库根>/
chmod +x <仓库根>/.claude/hooks/protect-acceptance.sh
```

- `.claude/hooks/protect-acceptance.sh`：Claude Code 的 PreToolUse Hook，拦截对 `acceptance/` 的 Edit / Write / MultiEdit。
- `.claude/settings.json`：把 Hook 挂到 `Edit|Write|MultiEdit`。
- `.pi/extensions/protect-acceptance.ts`：Pi 扩展，复用同一个脚本拦 write/edit（fail-closed），并把 `/feature`、`/acceptance-tests` 映射成 `/skill:<name>`。

如果目标仓库已有 `.claude/settings.json`，把 `hooks.PreToolUse` 这一段合并进去，不要整份覆盖。

## 用法

1. 写验收测试的会话必须带 `ACCEPTANCE_UNLOCK=1` 启动（`/feature` 第 2 步会自动这样拉起）。
2. 用户审阅后把 `acceptance/` 单独提交，记下这个冻结提交 sha。
3. 实现阶段任何写入都会被拒；认为测试有错时停下来说明，不要绕。
4. 收尾审查前必跑一次防绕过校验：

   ```bash
   git diff <验收冻结提交> -- acceptance/    # 必须为空
   ```

   Hook 拦不住 shell 里的 `sed -i`、`git checkout` 之类，这一条是最后防线。

## 依赖

`jq`（脚本解析 Hook 输入和输出 JSON 用）。
