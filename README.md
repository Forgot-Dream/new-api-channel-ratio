# New API Channel Ratio

让同一个请求分组按实际命中的渠道计费。用户继续使用原来的 API Key 和模型名，服务端根据路由结果选择倍率。

适配 [New API v1.0.0-rc.53](https://github.com/QuantumNous/new-api/tree/0143253591179419b6a1a374ee8e350018dd6c66)。这是需要重新编译的 Go 源码补丁。仓库仅包含独立的规则包、接入代码、安装器和测试。

## 配置示例

将下面的环境变量加到已打补丁的 New API 服务。渠道 ID 为示例值，请换成自己的数字 ID。

```yaml
services:
  new-api:
    environment:
      NEW_API_CHANNEL_RATIOS: '{"default":{"101":0.13,"202":0.16},"vip":{"101":0.10}}'
```

| 实际请求分组 | 成功渠道 | 最终分组倍率 |
| --- | ---: | ---: |
| default | 101 | 0.13 |
| default | 202 | 0.16 |
| vip | 101 | 0.10 |
| vip | 202 | 沿用 New API 原规则 |

- 外层键是实际使用的路由分组 `UsingGroup`，包括 Auto 选中的具体分组。用户的账户分组 `UserGroup` 可以与它不同。
- 内层键是渠道 ID 的十进制字符串。值直接覆盖最终分组倍率。若原倍率为 0.3，命中 0.13 后使用 0.13，两者不相乘。模型价格、用量和补全倍率仍由 New API 计算。
- 优先级从高到低为渠道特殊倍率、原有用户分组对请求分组的特殊倍率、普通分组倍率。未命中的请求走原有规则。路由优先级、权重和重试策略不变。
- 分组名称区分大小写。倍率必须是大于零的有限数字。重复键、字符串倍率、非规范 ID 和非法 JSON 会中止启动，防止配置错误导致意外计费。
- 启动时读取配置。修改容器环境变量后需重建应用容器。未设置、空字符串和 `{}` 都会关闭覆盖。没有新增数据库表或后台配置页面。

## 应用补丁

需要 Git 和 Python 3.9+。以下命令从本仓库根目录执行，使用单独的上游工作目录。

```sh
git clone --depth 1 --branch v1.0.0-rc.53 https://github.com/QuantumNous/new-api.git new-api
test "$(git -C new-api rev-parse HEAD)" = 0143253591179419b6a1a374ee8e350018dd6c66 || exit 1
python3 patch.py --check new-api
python3 patch.py new-api
git -C new-api status --short
```

安装器逐一校验五个接入文件的 SHA-256，确认匹配后再插入代码。已应用时重复运行不会重复插入。若有源文件变化、目标文件冲突、部分应用或路径含符号链接，安装器会停止。支持的上游版本以实际测试为准。

### Docker 构建

使用上游自带的 Dockerfile 构建前端和后端。建议给定制镜像使用单独的标签。

```sh
printf '%s' 'v1.0.0-rc.53+channel-ratio.1' > new-api/VERSION
docker build -t new-api-channel-ratio:v1.0.0-rc.53-1 new-api
```

在自己的 Compose 文件里把 New API 服务的 `image` 换为上述本地标签并添加环境变量。先在测试环境验证费率、余额、订阅和重试策略。若有自动更新脚本，请让它使用经过测试的定制镜像，直接换回官方镜像会失去补丁。新版本发布后建议先对照计费路径做兼容性检查。

### 计费行为

1. 首次请求从服务端选定的渠道读取 ID，分组解析完成后应用规则，参与预扣。
2. 每次重试使用新渠道的 ID 重新匹配。如果新渠道没有覆盖规则，恢复该分组的原始计费规则。高价重试使用新的预估额补足预扣，低价重试的差额留到结算时处理。
3. 消费日志中的 `group_ratio` 记录实际倍率。命中时使用 New API 自带的特殊倍率字段。日志中的渠道 ID 与分组可用来核对账单。全部尝试失败时沿用上游退款和违规收费策略。

接入同步文本中继的常规倍率、固定价格和阶梯表达式计费。包括 Chat Completions、Responses（含 Compact 和 Responses WebSocket）、Claude、Gemini 以及共用该结算路径的嵌入、重排、音频和 Alpha Search。异步任务、独立图片接口、Midjourney 及 Realtime 会话不在覆盖范围。模型广场在路由完成前仍显示上游原分组价格。

## 验证和回退

```sh
go test -race ./channelratio
python3 patch.py --check new-api
(cd new-api && go test ./pkg/channelratio ./relay/helper ./service ./relay ./controller)
```

[持续集成](.github/workflows/test.yml) 在上游源码副本中运行安装、后端和结算测试。[端到端测试](tests/smoke.py) 使用临时 SQLite、临时测试账户和本机模拟上游，分别核对普通和阶梯计费的预扣、重试、降价、退款及消费日志。测试二进制只嵌入占位首页，不能用来部署。

```sh
python3 patch.py --revert new-api
```

这条命令只还原补丁管理的源文件。手动写入的 VERSION、已构建的镜像和已运行的容器保持不变。线上若只想暂时停用规则，清空环境变量并重新创建应用容器即可。

## 许可范围

本仓库中由 Forgot-Dream 编写的原创文件使用 [MIT](LICENSE) 许可。项目独立维护，与 QuantumNous 无隶属关系。

上游 New API 保留其 [AGPL-3.0 许可](https://github.com/QuantumNous/new-api/blob/v1.0.0-rc.53/LICENSE) 和 [NOTICE](https://github.com/QuantumNous/new-api/blob/v1.0.0-rc.53/NOTICE)。应用补丁后的 New API 整体仍须按上游许可处理。保留原有署名、项目链接、修改说明及适用的许可文本。分发构建产物或通过网络提供修改版服务时，请按 AGPL 第 5、6、13 条等适用条款提供对应源码。网络服务应向远程交互用户显著提供免费获取所运行版本完整对应源码的途径。仅提供本补丁仓库的链接不足以替代完整对应源码。
