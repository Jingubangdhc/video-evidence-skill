# 可选的 cut.json

使用工具时，文件放单集根目录。以帧记主叙事区间，左闭右开。不要求在段界切画面。叠化、重叠素材、音频先入后出、字幕与镜头可以各走各的时间。下面是虚构算例，不能当真实材料。将两个假定原数改为来自原表的数据时，换上实际定位和来源。

```json
{
  "fps":30,"frames":120,
  "sources":{"A":{"url":"本片假设","where":"同店两周客流，人数假定","credit":"作者演示","use":"research","rights":"不作现场或统计原件"}} ,
  "claims":{
    "a":{"text":"上周100人","kind":"model","limit":"假设同店","sources":["A"],"value":100,"unit":"人"},
    "b":{"text":"本周120人","kind":"model","limit":"假设同店","sources":["A"],"value":120,"unit":"人"},
    "c":{"text":"增加20%","kind":"calculation","limit":"算例","sources":["A"],"value":20,"unit":"%","inputs":["b","a"],"op":"growth","basis":"以上周人数为分母"}
  },
  "shots":[{"id":"a1","start":0,"end":120,"action":"共用起点，两柱站稳才显示变化率","claims":["a","b","c"],"visuals":[],"qualifier":"假设算例","carry":"上周的100留在原地","sound":"短击落在差值","read":[[15,120],[37,117]],"block":[[61,70]],"need":1.2}]
}
```

- sources 的键是任意唯一代号。url 写原链接或明确的本地出处，where 写章节、行列、日期版本或时间码，credit 写署名，rights 写依据或限制。use 选 research（只查证）、review（已有本地审片依据，公开使用待核）、cleared（已按目标用途核过）。已知无权使用的素材不进预览。出镜原件用 files 列出相对路径。proofs 可列 screen 或 pdfshot 生成的 proof.json 相对路径，涉及 PDF 或网页存档时同时在 files 中列对应原始文件。来源 URL 与截图记录一致。给线上快照另记原文获得时间，captured 仅代表截图生成时间。
- claims 的 kind 可用 observed、reported、study、inference、calculation、model。每条给 text、sources 和真实边界 limit。论文研究另写 design、population、outcome、uncertainty。若是公开技术通报，用 reported 表述通报说了什么，将推断拆出。关键信息缺失时说明，不能得出超出资料的结论。
- 工具支持两个同单位输入按顺序做 delta（前减后，% 端点用 20、25 表示，差的单位写「个百分点」，普通数保留原单位）、ratio（前除后，倍）、growth（以后者为基期，%）。结果写 basis、value、unit，小数位 places 默认 2，十进制 half-even，原数不得先舍入。同比基期为零或负值、加权指标等另写当集计算并核适用性。把计算输入的真实来源一并挂到结果上。
- shots 的主段逐段覆盖全片。claims 说明这段说了什么，visuals 只列实际出镜的素材，不把没上屏的事实出处混入。纯代码示意可为空数组。没有事实主张时 claims 给空数组并写 purpose。推断、模型和基于模型的算例必须写 qualifier 并在画面或口播中落实。action、carry、sound 分别写动作、视线或断点、声点或有意留静。可加 caption、cue、落版坐标等自用字段。read 列各项必须共读的清晰区间，block 列不宜阅读的区间，need 是本镜自行估的秒数。脚本只报最长连续交集。先后辨认不需要填共读区间。
- 输出 JS 给每集使用 globalThis.CUT，附 proof 字典，以元数据相对路径为键。它是本地制作数据，可能含私有地址，外发前按需精简。--seal 对清单及声明的本地文件留指纹，--verify 比较同一版。--release 仅查已声明素材的使用范围。架构检查不做新闻真伪、版权、实际像素可读性或声音判断。
