# guizectl

使用 Go 1.27.4 在本目录独立构建和测试。程序只使用 Go 标准库。

```sh
go version
go test ./...
go build -trimpath -o guizectl .
./guizectl --help
./guizectl --version
```

在 Windows 上用 `go build -trimpath -o guizectl.exe .` 构建，再运行 `.\guizectl.exe --help` 或 `.\guizectl.exe --version`。

- 无参数与 `help`、`-h`、`--help` 都显示帮助。
- `version` 和 `--version` 输出当前开发版本。
- 成功时输出到标准输出并退出 0。未知命令或多余参数在标准错误给出用法并退出 2。正常命令写入标准输出失败时退出 1。
