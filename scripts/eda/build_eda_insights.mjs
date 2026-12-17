import fs from "node:fs/promises";
import path from "node:path";
import { createRequire } from "node:module";
import { pathToFileURL } from "node:url";

const [dataFile, outputDir, moduleDir, skillDir, validationPython] = process.argv.slice(2);
process.env.RUNTIME_NODE_MODULES = moduleDir;
const requireArtifact = createRequire(path.join(moduleDir, "..", "resolver.cjs"));
const { Presentation, PresentationFile } = await import(
  pathToFileURL(requireArtifact.resolve("@oai/artifact-tool")).href
);
const helpers = path.join(skillDir, "container_tools");
const { finalizePresentation, makeSpeakerNotesParagraphs } = await import(
  pathToFileURL(path.join(helpers, "artifact_tool_utils.mjs")).href
);

const data = JSON.parse(await fs.readFile(dataFile, "utf8"));
const C = { bg: "#F8FAFD", navy: "#23354A", teal: "#167D8D", slate: "#53677A",
  line: "#D2E0E9", mutedBar: "#8FA9BA", rust: "#AC4D31" };
const font = "Arial";
const invisible = { style: "solid", fill: "none", width: 0 };
const format = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
const integer = new Intl.NumberFormat("vi-VN");
const pm = "PM2.5 (µg/m³)";
const source = "Nguồn GlobalAirBench, 2025";
const sourceFile = "GlobalAirBench, global_air_quality_v5.parquet, 2025 (UTC).";

function rectangle(slide, name, left, top, width, height, fill) {
  return slide.shapes.add({
    name, geometry: "rect", position: { left, top, width, height }, fill, line: invisible,
  });
}

function textbox(slide, name, text, left, top, width, height, style = {}) {
  const { size = 17, color = C.navy, bold = false, alignment = "left" } = style;
  const box = slide.shapes.add({
    name, geometry: "textbox", position: { left, top, width, height },
    fill: "none", line: invisible,
  });
  box.text = text;
  box.text.style = { typeface: font, fontSize: `${size}pt`, color, bold, alignment,
    wrap: "none", autoFit: "none", insets: 0, verticalAlignment: "middle" };
  return box;
}

function chrome(slide, copy) {
  slide.background.fill = C.bg;
  rectangle(slide, "Section mark", 46, 37, 6, 26, C.teal);
  textbox(slide, "Section", "Phần 2 – EDA", 62, 34, 380, 31,
    { size: 13, color: C.teal, bold: true });
  textbox(slide, "Brand", "GlobalAirBench", 990, 34, 243, 28,
    { size: 10, color: C.slate, bold: true, alignment: "right" });
  textbox(slide, "Title", copy.title, 53, 81, 1167, 56, { size: 28, bold: true });
  textbox(slide, "Subtitle", copy.subtitle, 53, 141, 1167, 30,
    { size: 16, color: C.slate });
  rectangle(slide, "Footer rule", 53, 675, 1174, 1, C.line);
  textbox(slide, "Source", `${copy.source ?? source}. ${copy.footnote}`, 53, 682, 1108, 24,
    { size: 10, color: C.slate });
  textbox(slide, "Page number", "XX / XX", 1153, 682, 74, 24,
    { size: 10, color: C.slate, alignment: "right" });
}

function exhibit(slide, copy) {
  textbox(slide, "Panel heading", copy.exhibit, 53, 211, 733, 31,
    { size: 16, bold: true });
  const style = { typeface: font, fontSize: copy.distribution ? "10pt" : "13pt", fill: C.slate };
  const grid = { style: "solid", fill: C.line, width: 1 };
  slide.charts.add("bar", {
    position: { left: 53, top: 252, width: 753, height: 366 },
    titlePlacement: "none", chartFill: "none", chartLine: invisible,
    plotAreaFill: "none", plotAreaLine: invisible, hasLegend: false,
    barOptions: { direction: "column", grouping: "clustered",
      gapWidth: copy.distribution ? 30 : copy.categories.length === 4 ? 68 : 115 },
    categories: copy.categories,
    series: [{
      name: copy.series ?? pm, values: copy.values.map(value => Number(value.toFixed(copy.percent ? 4 : 2))),
      fill: C.teal, line: invisible, valuesFormatCode: copy.numberFormat ?? "0.0",
      points: copy.colors.map((fill, idx) => ({ idx, fill, line: invisible })),
    }],
    xAxis: { textStyle: style, line: grid },
    yAxis: { min: 0, max: copy.max, majorUnit: copy.step, textStyle: style,
      line: invisible, numberFormatCode: copy.percent ? "0%" : "0", majorGridlines: grid },
    dataLabels: { showValue: true, position: "outEnd", showCategoryName: false,
      showSeriesName: false, showLegendKey: false, showPercent: false, showBubbleSize: false,
      numberFormatCode: copy.numberFormat ?? "0.0", numberFormatSourceLinked: false,
      textStyle: { ...style, fontSize: copy.distribution ? "11pt" : "17pt", bold: true, fill: C.navy } },
  });

  rectangle(slide, "Annotation rail", 841, 269, 3, 260, C.line);
  textbox(slide, "Annotation value", copy.callout, 869, 310, 337, 96,
    { size: 50, bold: true, color: copy.distribution ? C.rust : C.teal });
  copy.annotation.forEach((line, index) => {
    textbox(slide, "Annotation line", line, 873, 416 + index * 35, 350, 32,
      { size: 17, color: C.navy });
  });
  if (copy.peak) {
    textbox(slide, "Extreme year", copy.peak.heading, 873, 508, 350, 28,
      { size: 15, bold: true });
    copy.peak.lines.forEach((line, index) => {
      textbox(slide, "Extreme observation", line, 873, 539 + index * 24, 350, 24,
        { size: 12, color: C.slate });
    });
  }
}

function recordsExhibit(slide, records) {
  const chartText = { typeface: font, fontSize: "11pt", fill: C.slate };
  const grid = { style: "solid", fill: C.line, width: 1 };
  const pieColors = [C.teal, "#477CA2", "#E4A84C", C.rust, "#7D78A6", C.mutedBar];
  textbox(slide, "Year chart heading", "Số bản ghi theo năm (triệu)", 53, 206, 590, 32,
    { size: 16, bold: true });
  slide.charts.add("bar", {
    position: { left: 53, top: 253, width: 628, height: 333 },
    titlePlacement: "none", chartFill: "none", chartLine: invisible,
    plotAreaFill: "none", plotAreaLine: invisible, hasLegend: false,
    barOptions: { direction: "column", grouping: "clustered", gapWidth: 48 },
    categories: records.years.map(({ year }) => String(year)),
    series: [{ name: "Triệu bản ghi", values: records.years.map(({ count }) => count / 1_000_000),
      fill: C.teal, line: invisible }],
    xAxis: { textStyle: chartText, line: grid },
    yAxis: { min: 0, max: 2.5, majorUnit: 0.5, textStyle: chartText,
      line: invisible, numberFormatCode: "0.0", majorGridlines: grid },
    dataLabels: { showValue: true, position: "outEnd", numberFormatCode: "0.00",
      numberFormatSourceLinked: false, textStyle: { ...chartText, bold: true, fill: C.navy } },
  });
  textbox(slide, "Continent chart heading", "Tỷ trọng bản ghi theo châu lục", 713, 206, 510, 32,
    { size: 16, bold: true });
  slide.charts.add("pie", {
    position: { left: 710, top: 274, width: 287, height: 287 },
    titlePlacement: "none", chartFill: "none", chartLine: invisible, hasLegend: false,
    categories: records.continents.map(({ name }) => name),
    series: [{ name: "Số bản ghi", values: records.continents.map(({ count }) => count),
      points: pieColors.map((fill, idx) => ({ idx, fill, line: invisible })) }],
  });
  records.continents.forEach(({ name, count }, index) => {
    const y = 308 + index * 36;
    rectangle(slide, `Continent key ${index}`, 1003, y + 7, 13, 13, pieColors[index]);
    textbox(slide, `Continent name ${index}`, name, 1023, y, 132, 26,
      { size: 12, bold: index === 0 });
    textbox(slide, `Continent share ${index}`, `${format.format(100 * count / records.total)}%`, 1157, y, 69, 26,
      { size: 12, bold: index === 0, alignment: "right" });
  });
}

const { records, locations, seasons, wind, outliers } = data;
const ratio = locations[0].median / locations.at(-1).median;
const seasonsRatio = seasons.values[0] / seasons.values[1];
const bins = outliers.edges.map((lower, index, edges) => index === edges.length - 1
  ? `>${format.format(lower)}`
  : `${format.format(lower)}–${format.format(edges[index + 1])}`);
const peak = outliers.peak;
const fullPeriodSource = `GlobalAirBench, global_air_quality_v5.parquet, ${outliers.start}–${outliers.end} (UTC).`;

const slides = [
  {
    title: "Số bản ghi tăng mạnh từ 2024, châu Âu đóng góp nhiều nhất",
    subtitle: `${integer.format(records.total)} bản ghi theo giờ từ 01/2020 đến ${records.end} (UTC)`,
    records,
    source: `Nguồn GlobalAirBench, 01/2020–${records.end}`,
    sourceFile: fullPeriodSource,
    footnote: "Năm 2026 tính đến hết tháng 11. Mỗi dòng dữ liệu được tính là một bản ghi.",
    cues: [
      `Số bản ghi tăng từ ${integer.format(records.years[3].count)} năm 2023 lên ${integer.format(records.years[4].count)} năm 2024.`,
      `Châu Âu có ${integer.format(records.continents[0].count)} bản ghi. Tỷ trọng được tính theo số dòng dữ liệu tại các trạm trong từng châu lục.`,
    ],
    detail: `Đếm tất cả dòng theo năm UTC và ghép tọa độ trạm với station_continents.csv. Theo năm: ${records.years.map(row => `${row.year}: ${integer.format(row.count)}`).join(", ")}. Theo châu lục: ${records.continents.map(row => `${row.name}: ${integer.format(row.count)}`).join(", ")}.`,
  },
  {
    title: "PM2.5 chênh lệch lớn ngay trong châu Á",
    subtitle: "Bốn nhóm trong mẫu năm 2025, mỗi nhóm có 3–6 điểm đo",
    exhibit: "Mức PM2.5 điển hình ở các điểm đo (µg/m³)",
    categories: locations.map(({ label }) => label),
    values: locations.map(({ median }) => median),
    max: 80, step: 20, colors: [C.rust, C.teal, C.mutedBar, C.mutedBar],
    callout: `Gần ${Math.round(ratio)} lần`,
    annotation: ["Mức điển hình ở nhóm", "Pakistan so với nhóm Nhật Bản"],
    footnote: "Mỗi điểm có từ 1.000 giờ đo. Mỗi nhóm dùng trung vị của các trung vị cấp điểm.",
    cues: [
      "Việt Nam nằm giữa hai đầu của so sánh, với mức điển hình 44 µg/m³ tại ba điểm đo trong mẫu.",
      "Các nhóm gồm ít điểm đo. Dùng chúng để thấy độ chênh trong mẫu châu Á. Mức độ đại diện cho từng nước phụ thuộc vào nơi đặt trạm và thời gian đo.",
    ],
    detail: locations.map(({ label, sites, median }) => `${label} có ${sites} điểm, trung vị ${format.format(median)} µg/m³`).join(". ") + ".",
  },
  {
    title: "Ở châu Âu, PM2.5 đầu năm cao hơn giữa hè",
    subtitle: "Theo dõi cùng 75 điểm đo trong cả năm 2025",
    exhibit: "Mức PM2.5 điển hình theo giai đoạn (µg/m³)",
    categories: ["Tháng 1–2", "Tháng 7–8"],
    values: seasons.values, max: 26, step: 5, colors: [C.rust, C.teal],
    callout: `${seasons.higher} / ${seasons.sites}`,
    annotation: ["điểm đo có PM2.5 cao hơn", "trong tháng 1–2"],
    footnote: "Mỗi điểm có từ 168 giờ đo mỗi tháng. Tính trung vị tháng trước khi tổng hợp theo giai đoạn.",
    cues: [
      `Mức điển hình tháng 1–2 gấp khoảng ${format.format(seasonsRatio)} lần tháng 7–8. Giữ nguyên nhóm điểm đo giúp so sánh thời gian mà tránh việc thay đổi thành phần trạm.`,
      "So sánh hai giai đoạn trong năm 2025. Có thể chuyển sang câu hỏi tiếp theo về vai trò của điều kiện thời tiết.",
    ],
    detail: "Với từng điểm đo, lấy trung vị của hai trung vị tháng cho mỗi giai đoạn. Sau đó lấy trung vị giữa 75 điểm. Tháng xác định theo UTC.",
  },
  {
    title: "Phân bố PM2.5 và các giá trị ngoại lệ",
    subtitle: `${integer.format(outliers.total)} số đo theo giờ từ ${outliers.start} đến ${outliers.end} (UTC)`,
    exhibit: "Tỷ trọng số đo theo dải PM2.5 (µg/m³)",
    categories: bins,
    series: "Tỷ trọng số đo", values: outliers.counts.map(count => count / outliers.total),
    distribution: true, numberFormat: "0.0%", percent: true, max: 0.8, step: 0.2,
    colors: bins.map((_, index) => index < 4 ? C.teal : C.rust),
    callout: `${format.format(100 * outliers.high / outliers.total)}%`,
    annotation: ["số đo thuộc nhóm ngoại lệ", `vượt ${format.format(outliers.upper)} µg/m³`],
    peak: {
      heading: `Cụm cực trị năm ${peak.year}`,
      lines: [
        `Đỉnh ${format.format(outliers.max)} µg/m³ tại ${peak.station}`,
        `${integer.format(peak.above3000)} số đo trên 3.000 µg/m³ ${peak.extremeMonth ? `trong tháng ${peak.extremeMonth}` : "tại trạm"}`,
      ],
    },
    source: `Nguồn GlobalAirBench, ${outliers.start}–${outliers.end}`,
    sourceFile: fullPeriodSource,
    footnote: `Cột cam là ngoại lệ theo IQR. Cột cuối gộp các số đo trên ${format.format(outliers.edges.at(-1))} µg/m³.`,
    cues: [
      "Các cột cho biết số đo theo giờ tập trung ở dải nồng độ nào. Chỉ vào phần đuôi màu cam để giải thích các giá trị ngoại lệ.",
      `Có ${integer.format(outliers.high)} số đo trên ngưỡng ngoại lệ và ${integer.format(outliers.low)} số đo dưới ngưỡng. Giá trị lớn nhất là ${format.format(outliers.max)} µg/m³.`,
      `Đỉnh tại ${peak.station} vào ${peak.utc}. Trung vị của trạm trên toàn kỳ là ${format.format(peak.stationMedian)} µg/m³. Cụm số đo cao cần đối chiếu với cờ chất lượng hoặc hồ sơ vận hành để xác định nguyên nhân.`,
      `So sánh gió trên mẫu năm 2025 cho thấy ${wind.higher}/${wind.sites} điểm có PM2.5 cao hơn khi gió yếu.`,
    ],
    detail: `Quy tắc Tukey dùng Q1 = ${outliers.q1.toFixed(2)} và Q3 = ${outliers.q3.toFixed(2)} µg/m³. Ngưỡng dưới và trên theo 1,5 × IQR lần lượt là ${outliers.lower.toFixed(4)} và ${outliers.upper.toFixed(4)} µg/m³. Bảy dải hữu hạn có độ rộng bằng một phần tư ngưỡng trên. Dải cuối gộp phần còn lại. Đếm số đo ở khoảng (cận dưới, cận trên], tính cả 0 trong khoảng đầu. Tỷ lệ ngoại lệ và đỉnh từng năm là ${outliers.annual.map(row => `${row.year} có ${format.format(100 * row.high / row.total)}% và đỉnh ${format.format(row.max)} µg/m³`).join(", ")}.`,
  },
];

const presentation = Presentation.create({ slideSize: { width: 1280, height: 720 } });
for (const copy of slides) {
  const slide = presentation.slides.add();
  chrome(slide, copy);
  if (copy.records) recordsExhibit(slide, copy.records);
  else exhibit(slide, copy);
  slide.speakerNotes.text = makeSpeakerNotesParagraphs({
    cues: copy.cues,
    sources: [`${copy.sourceFile ?? sourceFile} ${copy.detail}`],
  });
}

const candidatePath = path.join(outputDir, "insight-charts.pptx");
const finalDir = path.join(outputDir, "final");
await fs.mkdir(finalDir, { recursive: true });
await (await PresentationFile.exportPptx(presentation)).save(candidatePath);
await finalizePresentation({
  workspaceDir: outputDir,
  candidatePath,
  finalPath: path.join(finalDir, "insight-slides.pptx"),
  receiptPath: path.join(outputDir, "validation.json"),
  pythonExecutable: validationPython,
  integrityValidatorPath: path.join(helpers, "inspect_presentation_package_integrity.py"),
  layoutValidatorPath: path.join(helpers, "inspect_presentation_layout_geometry.py"),
  layoutArgs: ["--expected-slide-size-emu", "12192000,6858000", "--cover-role", "none"],
  requestedSlideCount: slides.length,
  coverOmissionRequestQuote: "Chỉ cập nhật bốn slide EDA trong bài trình chiếu hiện tại.",
  requiredNativeChartOwnerSlides: [1, 2, 3, 4],
  materializeLiteralChartWorkbooks: true,
  chartSources: Object.fromEntries([slides[0], ...slides].map((copy, index) => [
    `ppt/slides/charts/chart${index + 1}.xml`, `${copy.sourceFile ?? sourceFile} ${copy.detail}`,
  ])),
  fontPolicy: { basis: "design", families: [font] },
  verifyArtifactToolImport: true,
});
