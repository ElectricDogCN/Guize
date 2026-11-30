# OPS-038 固定预留验证

实际主线基线 4700bf8eaaa6642123eb3e560534430a5a326452，受测修订源 e1d849a6f29934f348e1800966cf0dfb65a30fd8。专用容器执行全部 13 项预留原生检查，退出均为 0。27 份原件逐项核验，清单摘要 e828c61c44e349f44d541e30b0b99cec70ae6712388cbb63af9681ae29aefd0d。从 native-reservation-e1d849a6 运行 sha256sum -c SHA256SUMS 复算。[可取回原件](../native-reservation-e1d849a6/SHA256SUMS) · [实际命令、退出码及对应原件](../commands.txt)

初稿 35ced3a00941bed6fce6cd724a3500fc0458548c 为 11 项通过，转换和生命周期因重复声明自有证据拒绝。保留两项原输出供复查。最终 PR 头另行核验本次证据变化及完整官方 CI。[原失败摘录](../initial-reservation-35ced3a0/SHA256SUMS)
