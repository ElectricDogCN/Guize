# OPS-040 登记验证

记录登记候选的原生控制、完整官方源与实际主线验证。见 [固定范围](../scope.json)。

## 实施定向结果

固定代码 `1509e25a3f5f82123f13de0bddf740dd0d6e31c5` 在原生 Linux 通过全部 13 项 Git 源码归属回归，耗时 1.828 秒。两项新增回归覆盖纠正后的真实登记合入和已证实的等待释放。原测试继续覆盖错误树、未知来源、范围外变更及缺失检查点。现行 POC-003 和 POC-005 的正式资格需要在实际实施主线上以原归档完整复验。[定向回执](../implementation/recorded-source-validation.json)

## 源分支上的历史归属复验

独立技术审查发现预览分支需要复用早先已经合入的旧记录。以真实 Git 历史构造未合入的候选作为对照，旧校验器在该分支拒绝有效旧登记。修订后的 `3588e8aac1b858a56f8ca9700eae5f3159df542c` 复用已在主线第一父链的旧合入，并继续拒绝移出主线的旧合入。固定源的 14 项定向回归全部通过，耗时 39.854 秒。[前后对照及原件摘要](../implementation/preview-canonical-landing-validation.json)

## 审查修订定向验证

固定代码 `be8a1a2966d5010105126bb951b8444559902669` 在 WSL 原生 Linux 通过 15 项源码归属回归，耗时 51.055 秒。检查覆盖旧登记草稿的任务说明与登记表对应关系，以及引用已验收等待记录时对实际主线合入和检查点的核验。较早修订有一项对照测试未通过，原日志摘要随结果保留。[定向回执](../implementation/review-boundary-validation.json)

## 等待检查点范围验证

固定代码 `0296a2897086c5b126fe792239bc8f92aa2c23b6` 在 WSL 原生 Linux 通过全部 15 项，耗时 51.864 秒。两种等待检查点路径与普通自身证据分别分类，原合法登记、等待释放和已验收同步保持通过。草稿逐边和净差异都执行这项路径判定。[定向回执](../implementation/wait-checkpoint-boundary-validation.json)

## OPS-040 正常结项验证

Status: PASS

实施 `925cd2fd231094c3f0bd618d17a04bbc115fce36` 的实际 Review `6850a8f4b40c93345260785979e090c817a5aff2` 通过完整源及主线官方 CI 的同一 1,135 项、11 项原生和两条历史边。最终结项和实际主线另行执行完整门禁。[原始记录](../completion/normal-review-receipts.json)
