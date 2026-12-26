# 接线与复现

在任意新项目里按需运行下面的命令。执行者负责实际操作和验证。PowerShell 示例中 $S 是当前 Skill 文件夹，$P 是原库外的全新单集目录。保留用户给定的路径。默认安装可从下列位置进入。

```powershell
$S=Join-Path $HOME '.codex\skills\evidence-video'
$r=Get-Content -LiteralPath "$S\roots.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$B=if ($env:KV_BASE) {$env:KV_BASE} else {$r.base}
$V=if ($env:KV_COMPANION) {$env:KV_COMPANION} else {$r.companion}
$run=Join-Path $B '运行环境\run.cmd'
$env:PYTHONUTF8='1'
$env:PYTHONDONTWRITEBYTECODE='1'
& $run --check
& $run python "$S\scripts\studio.py" doctor
```

如果位置变了，先找实际的 目录.md、KNOWLEDGE_INDEX.md，在本次进程设置 KV_BASE、KV_COMPANION。doctor 查文件存在性，不证明能渲染。原环境未就绪先读原库运行环境/README.md，不默默在原库装包。原库暂缺仍可查证、写脚本、做独立预演。七项扩展缺失影响逐字网页截图和配套工具，可改用有出处的手工定位并明确复核方式。

## 起一集

```powershell
& $run python "$B\背景音乐\_工具\music.py" list
& $run python "$S\scripts\studio.py" new $P
```

开工选择见原则 23。上面的 new 只建新目录。二维工作副本保留原 build、音频与渲染器，去除示例场景、示例字幕和人物引用，加入 F_evidence.js。仍要改 A_setup.js 的时长、片名、颜色等及 project.json，自己写场景。独立三维可用 new $P --engine 3d，按 3D制作流程/引擎模板/README.md 更换示例和底图。使用原库背景音乐说明中对应实际选择的 music.py use，填写真实选择。selftest 仅限临时测试，不能代替用户决定。

## 实拍占主要篇幅时

批量长视频、同类动作对剪和多机位素材用 [多素材混剪](montage.md)。可以直接做视频版预览，或把其中一个段落作为原库工程的素材。短小逐帧动效仍可用下文的 Canvas 方法。

## 需要真截图时

```powershell
Set-Location -LiteralPath $P
& $run node "$S\scripts\screen.cjs" $url 'article p' $phrase raw\news01
& $run node "$S\scripts\screen.cjs" $url 'p' $phrase raw\news02 raw\original.html
& $pdfPython "$S\scripts\pdfshot.py" raw\report.pdf 4 raw\p4 --text '32.0' --url $pdfUrl
```

两种网页方式选一。使用唯一正文短语，输出新目录，含未加批注的 excerpt.png、context.png 和 proof.json。EV_WIDTH 与 EV_SCALE 控制视口宽和像素倍率，改宽度再验跨行。线上调用复用七项扩展的 tools/evidence.cjs，检查实际字形和遮挡。存档方式只对已正常取得的公共 HTML 使用，禁脚本、外部资源与跳转，字体或布局可能不同，明示存档。页面不稳定、403、定位失效时查原因，不能复制不可信结果或复用旧截图冒充成功。

PDF 用 Python 3.11+、pdfplumber 和 PATH 内的 pdftoppm。优先用已有的 PDF 运行时，Windows 可检查 $HOME\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe，令 $pdfPython 指向实际可用的解释器。page.png 是物理整页，--text 是 PDF 文本层唯一位置，不保证像素正确。扫描件省略该参数，目视核对后另记坐标。手动标注归一化到整图 [0,1]，保留原坐标和版本。

## 从证据到镜头

```powershell
& $run python "$S\scripts\cut.py" cut.json --js 2d\build\F_manifest.js --table audit\镜头.tsv --seal audit\v01.json
& $run python "$S\scripts\cut.py" cut.json --verify audit\v01.json
```

[清单字段](cut.md)。改版后用新指纹名。把快照、帧序列、字体等也记入单集依赖。以下是二维原模板中的一段局部接线，替换路径、构图、事件和时段。长视频分区间预解码，不要将整片所有帧塞进内存。

```js
let still;
BUILDERS.push(async()=>{still=await EvidenceLens.read('../raw/news01/excerpt.png')});
SCENES.push({a:0,b:4,ui(t){
  const boxes=CUT.proof['raw/news01/proof.json'].boxes;
  const transform=EvidenceLens.placement(still,{x:240,y:300,w:2080,h:740,fit:'contain'});
  transform.draw(ui,(c,tx)=>{
    if(!boxes.every(q=>tx.visible(q)))throw Error('字框出界');
    EvidenceLens.mark(c,tx,boxes,seg(t,.7,1.35));
  });
}});
```

把主体交给 pic，共用 post 的光影。需要清晰保真的文档在 ui 层。源坐标可用 tx.point(u,v) 绑批注。短段实拍可用 ffmpeg 按已知源时间解码，在 BUILDERS 中预载，EvidenceLens.sample(序列,源秒,源帧率) 取帧。可变帧率先追 PTS，再固定取样，注明调速、裁口和实拍时段。用同一时间重入测试是否一致。

## 口播、预览与检查

有实际录音和 SRT 时运行下列第一行。无口播跳过，别伪造对白。原版音频脚本不自动混入人声，要在本集叠入保留的口播母带，并在最终混音后测响度。切换镜头由语义决定。旧工程改一段时可按扩展 tools/segments.py 显式列依赖，避免错用缓存。

```powershell
& $run python "$V\tools\timeline.py" raw\voice.wav raw\voice.srt edit\timeline.json --fps 30
Set-Location -LiteralPath "$P\2d"
& $run .\build.cmd
& $run node tools/export_sfx.js
& $run python ../audio/audio.py
& $run node tools/smoke.js
& $run node "$B\预览审片\审片台\server.js" --project $P
```

已导出预览时可用 [verify_media.py](../scripts/verify_media.py) 全片解码，校验帧数、逐帧时间、音画起止、响度和真峰值。如果合成时直接复制了已经编码的音轨，传入 --master 还会比较解码后的 PCM16 指纹。有意重新编码时不做同指纹判断，应以片头、中段、结尾的波形和口型查漂移。CFR 帧率用正整数的流程适用，极短片段测得负无穷响度不作为验收结论。

```powershell
& $run python "$S\scripts\verify_media.py" "$P\preview.mp4" --cut "$P\cut.json" --master "$P\audio\mix.m4a" --out "$P\audit\v01-media.json"
```

每一步先看退出码，失败时别拿上一版 index 或混音继续。交互审片用原库审片台，按原说明备齐发布文案、封面和音画，浏览器启动受限时保留可直接播放的本地预览。检查实际解码的画面与音轨，含切点、首尾、真实原件和示意交界，不能只看源代码或无声拼图。
