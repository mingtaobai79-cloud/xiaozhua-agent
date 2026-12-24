# 客开代码引用面：实体 / 自定义微流程 的生成类路径 + 构建日志怎么拿

> 状态：**LIVE**（真发过导包编译的代码 + 真拉过 backBuild.log 构建日志）
> 场景：给 UDC 应用写 `-ext` 后端扩展（自定义微流程、自定义服务、事件监听）时，
> 本地源码里**没有**实体 / 微流程的生成类，但仍可直接引用它们的类名与方法签名，提交后随构建一并编译。

## 1. 规则一：生成类不在 `src/`，但编译期一定有

客开工程是 5 模块 maven 工程，parent 为 `<appName>`；`-ext` 依赖同版本的 `-biz` / `-web` / `-facade`。
UDC 实体与微流程的 Java 类由平台生成，落在这几个 jar 里；`-ext` 里手写代码只需引用全名：

- 编译能过 = 类在依赖 jar 里；不需要（也拿不到）生成的 `.java` 源码。
- 平台还会生成 `target/generated_stubs/`（源码形态的接口 stub，给 IDE 补全用，**不参与 git**）。
- 本地自检编译可用 JDK8 直接 `javac @args.txt`（args 里是该工程全部依赖 jar 的 classpath），
  退出码 0 即类名/签名对，不必等整包构建。

## 2. 规则二：包名 = `com.seeyon.<appName>`（不是 appId、不是 caption）

| 对象 | 生成位置（实测） | 说明 |
|---|---|---|
| UDC 实体 `<Entity>`（PascalCase，取实体 `name` 的驼峰） | `com.seeyon.<appName>.api.<Entity>AppService` / `com.seeyon.<appName>.dto.<Entity>Dto` | 方法如 `selectListByConditions(ListRequest.from())`；出入参套 `SingleRequest` / `SingleResponse` / `ListRequest` |
| 自定义微流程 `<Mf>`（PascalCase） | `com.seeyon.<appName>.api.microflow.<Mf>Service` | stub 源：`target/generated_stubs/com/seeyon/<appName>/custom/service/microflow/<Mf>ServiceService.java`；方法名/签名 = 微流程里定义的方法 |
| 自定义微流程 出入参 | `com.seeyon.<appName>.dto.microflow.<Mf>In` / `<Mf>Out` | 例：`<Mf>Out queryTicketByContract(<Mf>In in)` |
| 生成的 class 反查 | `target/inspect/com/seeyon/<appName>/{api,dto}/` | 样本里只有抽出来的若干 `.class`（非全量）；拿不准类名时看这里，不靠猜 |

`target/generated_stubs/` 里**只有微流程 stub**（`custom/service/microflow/` + `dto/microflow/`），
不含实体的 `api`/`dto` —— 实体的生成类只在依赖 jar 里，`target/inspect` 是抽样的 class。

两条要点：

- **微流程 Service 可直接 `@Autowired`**，也可被 `@RestController` 包一层 HTTP 做联调
  （`@RequestMapping("/<appName>/open/api/...")` 这类是客开自己的 controller，不是平台接口）。
- **实体 AppService 与 UDC 元数据同名同形**：实体叫 `XxxYyy`，类就是 `XxxYyyAppService`；
  自定义对象 / 普通实体 / 归档实体都用同一套命名。

## 3. 规则三：引用「已建好的东西」不依赖构建产物表

建完实体 / 微流程后写代码，需要确认的只有三件：
1. 实体或微流程的 `name`（→ 类名）
2. 出入参 DTO 字段（→ `dto.<Entity>Dto` / `dto.microflow.<Mf>In|Out`）
3. 方法名（微流程 → 微流程定义里的方法；实体 → `api` 类里的标准方法）

这三件从 UDC 设计态就能拿到，不需要先构建一次。

## 4. 构建日志怎么拿（真拉过）

**触发与监听**（详见 `build-deploy-live-workflow.md`）：

```
udcRuntimeDeployNormalPost(deployDto{appId,deployType,projectType,terminalType}) → deployId
→ 轮询 udcRuntimeSearchDeployStatusDeployIdPost(path:{deployId}) → state RUNNING → SUCCESS / FAIL
```

**编译构建日志**（不是容器日志）：

- `state=FAIL` 时 `content[0]` 里 `msg` 给错误摘要 + 报错类位置（如 `AbstractDeployService.java:242`），
  `compileLogUrl` 指向日志。
- 不查 deployId 也能拉：`udcSandboxBuildInfoAppGet` 返回的构建信息文本里自带一行
  `编译构建过程明细日志: <host>/service//udc/file/download?storageKey=compile-info/<appId>/<buildVersion>/backBuild.log`
  （`service//` 双斜杠是原文形态）。
- 下载：`GET /service/udc/file/download?storageKey=compile-info/<appId>/<buildVersion>/backBuild.log`（带登录 cookie）。
- 日志正文是构建过程分段（元数据准备 / 一致性检测 / 生成后端代码 / 打包 / 镜像部署），
  报错行前缀 `[ERROR]`；编译失败时里面是 maven 的 `COMPILATION ERROR` / `error:` 行
  （`Reactor Summary` 里看是 `-ext` 还是 `-facade` 挂）。

**负证据**：`GET /service/udc/deploy/back-build-log/<appId>` 与
`GET /service/udc/sandbox/back-build-log/<appId>` 都是 **404**（Whitelabel Error Page），别用。

**`delta-build-info` 不能当 RELEASE 构建的轮询源**（它只记最近一次 delta 结果，
RELEASE 构建根本不写；见 `build-deploy-live-workflow.md` §6）。

## 5. Evidence

```
① 生成类/stub 路径   <ext 工程>/target/generated_stubs/**、target/inspect/**（实测 javap/源码）
② 包名引用实例       <ext 工程>/src/main/java/.../extend/controller/*.java（@Autowired 调 api.microflow.*）
③ 构建日志下载 URL   构建信息文本原文（LIVE，2026-11-16 会话回显；本机无抓包存档，可重跑复测）
④ 404 负证据         /service/udc/deploy/back-build-log/<appId>、/service/udc/sandbox/back-build-log/<appId>（同上，会话回显）
⑤ 本地编译自检       JDK8 `javac @args.txt`（LIVE）
```

不含：具体环境域名、appId、客户名、版本号、本机路径（这些在 `config/*.local.yaml` 或仓外凭据里）。
