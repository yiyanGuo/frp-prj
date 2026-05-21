
实时拓扑图。

完整架构：
                     外部访问者
                         |
                         v
                  公网 frps Server
                 /       |       \
                /        |        \
               v         v         v
            frpc-A    frpc-B    frpc-C
               ^         ^         ^
               |         |         |
          Agent-A   Agent-B   Agent-C
               \         |         /
                \        |        /
                 v       v       v
                   Web 管理平台
注意这里有两个方向：
控制流：
Agent -> Web 平台 拉取配置、上报状态
数据流：
外部用户 -> frps -> frpc -> 内网服务
这就是“控制平面”和“数据平面”分离。