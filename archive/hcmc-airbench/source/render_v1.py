"""Extend the offline feasibility dashboard with verified V1 experimental views."""

import json

import pandas as pd

from v1_common import RELEASE, REVIEW, SNAPSHOT, WORK


def rows(path, n=None):
    frame = pd.read_csv(path, low_memory=False, nrows=n)
    return json.loads(frame.to_json(orient="records", double_precision=6))


def main():
    results = rows(WORK / "benchmark_results.csv")
    forecasts = pd.read_csv(WORK / "benchmark_predictions.csv")
    forecasts = forecasts.loc[forecasts.design.eq("fixed_test") & forecasts.assumed_delay_h.eq(3)
                              & forecasts.common_support]
    fields = ["valid_time_utc", "lead_time_hours", "pm25_observed",
              "B0", "B1", "B2", "B3", "B4", "M1", "M2", "M3"]
    release = json.loads((RELEASE / "schema.json").read_text(encoding="utf-8"))
    payload = dict(
        scores=[row for row in results if row["model"] in ("B0","B1","B2","B3","B4","M1","M2","M3")],
        errors=rows(WORK / "verification_stratified.csv"), ci=rows(WORK / "benchmark_paired_ci.csv"),
        quality=rows(WORK / "observation_pm25_qc.csv"),
        evidence=rows(WORK / "grib_independent_check.csv"),
        forecasts=json.loads(forecasts[fields].round(3).to_json(orient="records")),
        schema=release,
    )
    body = (SNAPSHOT / "pipeline" / "dashboard.html").read_text(encoding="utf-8")
    body = body.replace("<h1>HCMC-AirBench</h1>", "<h1>HCMC-AirBench V1</h1>")
    body = body.replace("<li><a href=\"#mau\">Dữ liệu mẫu</a></li>",
                        '<li><a href="#mau">Dataset Explorer</a></li>'
                        '<li><a href="#phan-tich">Error Analysis</a></li>'
                        '<li><a href="#mo-hinh">Model Comparison</a></li>'
                        '<li><a href="#hieu-chinh">Forecast Improvement</a></li>')
    body = body.replace("<footer>", PANELS + "<footer>", 1)
    payload_json = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    scripts = '<script type="application/json" id="v1-data">' + payload_json + "</script>\n" + SCRIPT
    body = body.replace("</body>", scripts + "</body>", 1)
    (REVIEW / "dashboard.html").write_text(body, encoding="utf-8")


PANELS = """
<section id="schema-v1" class="panel">
<h2>Dataset Explorer · Schema V1</h2>
<div class="controls"><label>Bảng<select id="v1-schema-table"></select></label></div>
<p id="v1-schema-meta" class="note"></p>
<div class="scroll" tabindex="0" aria-label="Kiểu dữ liệu và khóa"><table id="v1-schema"></table></div>
<p><a href="DATA_DICTIONARY.md">Từ điển dữ liệu</a> · <a href="forecast_verification_preview.csv">CSV mẫu</a></p>
</section>
<section id="quality-v1" class="panel">
<h2>Data Quality · PM₂.₅ và ngoại lệ</h2>
<div class="scroll" tabindex="0" aria-label="Khoảng thiếu PM2.5"><table id="v1-gaps"></table></div>
<p class="note">Lịch dự kiến gồm mép cửa sổ khảo sát. Tệp CSV có chi tiết theo nguồn, tháng và hạn.</p>
<p><a href="quality_report.csv">Báo cáo chất lượng</a> · <a href="evidence/grib_independent_check.csv">Kiểm tra ecCodes và SHA-256</a></p>
</section>
<section id="phan-tich" class="panel">
<h2>Error Analysis</h2>
<div class="controls"><label>Kỳ<select id="v1-error-scope"></select></label>
<label>Nhóm<select id="v1-dimension"></select></label><label>Hạn<select id="v1-error-lead"></select></label></div>
<div class="scroll" tabindex="0" aria-label="Sai số theo nhóm"><table id="v1-error-table"></table></div>
</section>
<section id="mo-hinh" class="panel">
<h2>Model Comparison</h2>
<p class="note">Chỉ số trên tập chung các mô hình và cả năm hạn. Thời điểm quyết định là init NOAA dưới giả định độ trễ. CAMS đang thiếu quyền tải ADS.</p>
<div class="controls"><label>Kỳ đánh giá<select id="v1-fold"></select></label>
<label>Độ trễ giả định<select id="v1-delay"></select></label><label>Hạn<select id="v1-model-lead"></select></label></div>
<div class="scroll" tabindex="0" aria-label="Kết quả mô hình"><table id="v1-scores"></table></div>
<p><a href="ML_EXPERIMENT_REPORT.md">Phương pháp và giới hạn</a> · <a href="benchmark_results.csv">Kết quả CSV</a></p>
</section>
<section id="hieu-chinh" class="panel">
<h2>Forecast Improvement</h2>
<p class="note">CMT8, kỳ kiểm thử hồi cứu, độ trễ giả định 3 giờ. Các dòng đều có nhãn và kết quả của mọi mô hình.</p>
<div class="controls"><label>Tháng UTC<select id="v1-month"></select></label>
<label>Hạn<select id="v1-improve-lead"></select></label><label>Mô hình<select id="v1-method"></select></label></div>
<div class="legend"><span><i class="swatch obs"></i> Quan trắc</span><span><i class="swatch"></i> NOAA</span>
<span><i class="swatch" style="background:#695189"></i> Phương pháp chọn</span></div>
<canvas id="v1-chart" role="img" aria-label="PM2.5 quan trắc, NOAA và phương pháp hiệu chỉnh, microgam trên mét khối"></canvas>
<div id="v1-change" class="results" aria-live="polite"></div>
</section>
"""

SCRIPT = """
<script>
(() => {
  const v = JSON.parse($('v1-data').textContent);
  const h = [12,24,36,48,72].map(l => [l,'+'+l+'h']);
  const methods={B0:'NOAA gốc',B1:'Persistence',B2:'Seasonal naive',B3:'Bias cố định',
                 B4:'Bias trượt',M1:'Ridge',M2:'Random Forest',M3:'Gradient Boosting'};
  const errorDims={lead:'Toàn kỳ',local_hour:'Giờ Việt Nam',month:'Tháng UTC',season:'Mùa',
                   site:'Trạm',grid:'Tọa độ ô lưới'};
  const opt=(obj)=>Object.entries(obj);
  function schema() {
    const key=$('v1-schema-table').value, sc=v.schema[key];
    $('v1-schema-meta').textContent=number(sc.rows)+' dòng. Khóa chính '+sc.primary_key.join(', ')+'.';
    table('v1-schema',['Cột','Kiểu Parquet','Ô thiếu','Khóa ngoại'],
      sc.fields.map(f=>[f.name,f.dtype,f.nulls,sc.foreign_keys[f.name]?.join('.')]));
  }
  function errors() {
    const d=$('v1-dimension').value;
    const groups={lead:()=> 'Toàn kỳ',local_hour:r=>r.hour_local,month:r=>r.month,
      season:r=>r.season, site:r=>names[r.station_id],grid:r=>r.grid_latitude+', '+r.grid_longitude};
    const selected=v.errors.filter(r=>r.scope===$('v1-error-scope').value && r.dimension===d
                                    && r.lead_time_hours===+$('v1-error-lead').value);
    table('v1-error-table',['Nhóm','Số giờ đích','Số cặp','MAE','RMSE','Bias','Pearson','Spearman'],
      selected.map(r=>[groups[d](r),r.n_target_hours,r.n_pairs,r.mae,r.rmse,r.bias,r.pearson,r.spearman]));
  }
  function scores() {
    const selected=v.scores.filter(r=>r.fold===$('v1-fold').value &&
      r.assumed_delay_h===+$('v1-delay').value && r.lead_time_hours===$('v1-model-lead').value);
    table('v1-scores',['Mô hình','Giờ đích chung','MAE','RMSE','MedAE','Bias','Pearson','Coverage'],
      selected.map(r=>[methods[r.model],r.target_hours,number(r.mae,2),number(r.rmse,2),
                       number(r.medae,2),number(r.bias,2),number(r.pearson,3),number(100*r.coverage,1)+'%']));
  }
  function improved() {
    const method=$('v1-method').value;
    const selected=v.forecasts.filter(r=>r.valid_time_utc.startsWith($('v1-month').value) &&
                                          r.lead_time_hours===+$('v1-improve-lead').value);
    const chart=prepare('v1-chart');
    const high=ceiling(Math.max(0,...selected.flatMap(r=>[r.pm25_observed,r.B0,r[method]])));
    const scale=axes(chart, high, [1,8,15,22,28].map(d=>[(d-1)/30,String(d)]));
    const pos=r=>(+r.valid_time_utc.slice(8,10)-1 + +r.valid_time_utc.slice(11,13)/24)/31;
    const ctx=chart.ctx;
    for(const [key,color] of [['pm25_observed','#a34f15'],['B0','#126379'],[method,'#695189']]) {
      ctx.strokeStyle=color;ctx.lineWidth=1.5;ctx.beginPath();
      let previous=null;
      for(const row of selected) {
        const frac=pos(row), x=scale.x(frac), y=scale.y(row[key]);
        if(previous===null || frac-previous>.009) ctx.moveTo(x,y);
        else ctx.lineTo(x,y);
        previous=frac;
      }
      ctx.stroke();
    }
    const mae=key=>selected.length?selected.reduce((s,r)=>s+Math.abs(r[key]-r.pm25_observed),0)/selected.length:null;
    const before=mae('B0'), after=mae(method), area=$('v1-change');area.replaceChildren();
    tile(area,number(selected.length),'Giờ đích','article');
    tile(area,number(before,2),'MAE NOAA','article');
    tile(area,number(after,2),'MAE '+methods[method],'article');
    tile(area,number(after===null?null:after-before,2),'Chênh lệch MAE (µg/m³)','article');
  }
  fill('v1-schema-table',Object.keys(v.schema).map(k=>[k,k]),'forecast_verification');
  fill('v1-error-scope',[['cmt8_core','CMT8 năm chính'],['healthyair','HealthyAir']], 'cmt8_core');
  fill('v1-dimension',opt(errorDims),'month');
  fill('v1-error-lead',h,24);
  fill('v1-fold',[['retrospective_test','Kiểm thử hồi cứu'],['pooled','Rolling-origin'],['validation','Validation']], 'retrospective_test');
  fill('v1-delay',[[1,'1 giờ'],[3,'3 giờ'],[6,'6 giờ']],3);
  fill('v1-model-lead',[['all','Cả năm hạn'],...h],'all');
  fill('v1-month',['2026-06','2026-07','2026-08'].map(m=>[m,m]),'2026-08');
  fill('v1-improve-lead',h,24);
  fill('v1-method',opt(methods).slice(1),'M2');
  table('v1-gaps',['Trạm','Giờ dự kiến','Giờ hợp lệ','PM₂.₅ bằng 0','Khoảng thiếu dài nhất (giờ)'],
    v.quality.map(r=>[names[r.station_id],r.expected_hours,r.usable_hours,r.zeros,r.longest_gap]));
  const on=(ids,fn)=>ids.forEach(id=>$(id).addEventListener('change',fn));
  on(['v1-schema-table'],schema);on(['v1-error-scope','v1-dimension','v1-error-lead'],errors);
  on(['v1-fold','v1-delay','v1-model-lead'],scores);
  on(['v1-month','v1-improve-lead','v1-method'],improved);window.addEventListener('resize',improved);
  schema();errors();scores();improved();
})();
</script>
"""

if __name__ == "__main__":
    main()
