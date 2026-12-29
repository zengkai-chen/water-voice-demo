<script setup>
import { computed, ref } from "vue";
// The containing Vue application supplies a query function and keys this component by caseId.
const props=defineProps({
  caseId:{type:String,required:true},
  query:{type:Function,required:true},
});
const draft=ref("查泥位趋势"), original=ref("");
const imported=ref(null), result=ref(null), pending=ref(false), problem=ref("");
const examples=["查泥位趋势","1号池近一小时出水浊度趋势","机加池最新泥位","机加池过去一小时的平均泥位","排泥前检查的规程"];
const askMore=computed(()=>result.value?.state==="NEED_CLARIFICATION");
const series=computed(()=>result.value?.output?.series || []);
const values=computed(()=>series.value.map(p=>p[1]));
const bounds=computed(()=>[Math.min(...values.value),Math.max(...values.value)]);
const path=computed(()=>{
  const [min,max]=bounds.value;
  return values.value.map((v,i)=>[10+480*i/Math.max(1,values.value.length-1),max===min?64:112-(v-min)*96/(max-min)].join(",")).join(" ");
});
function reset(text=""){
  if(pending.value)return;
  draft.value=text;original.value="";result.value=null;problem.value="";imported.value=null;
}
function editDraft(){
  if(!askMore.value && result.value){
    result.value=null;
    imported.value=null;
    original.value="";
  }
  problem.value="";
}
function acceptTranscript(sample){
  if (pending.value || sample?.contract_version !== "0.2" || sample.uploaded_input ||
      sample.stage_status?.asr !== "precomputed_demo" || !sample.asr || !sample.audio ||
      typeof sample.normalization?.normalized_text !== "string" ||
      !sample.normalization.normalized_text.trim() || sample.normalization.normalized_text.length > 200) return false;
  reset(sample.normalization.normalized_text);
  imported.value=sample;
  return true;
}
defineExpose({acceptTranscript});
async function submit(){
  if(pending.value||!draft.value.trim())return;
  pending.value=true;problem.value="";
  const more=askMore.value;
  const question=more?original.value:draft.value.trim();
  try{
    result.value=await props.query({case_id:props.caseId,question,supplement:more?draft.value.trim():null});
    original.value=question;
    if(askMore.value)draft.value="";
    else if(more)draft.value=question+"，"+result.value.input;
  }catch(e){problem.value=e.message;}
  finally{pending.value=false;}
}
</script>
<template>
<section class="lab">
  <div class="intro">
    <div>
      <small>公开演示　 /　机加池 · {{caseId}}</small>
      <h2>自然语言查询与澄清</h2>
      <p>直接提问，查询模拟时序数据和示例词条。缺少条件时，系统会追问一次。</p>
    </div>
    <svg viewBox="0 0 220 88" aria-hidden="true">
      <path d="M4 16H216M4 44H216M4 72H216" stroke="currentColor" opacity=".22" stroke-dasharray="4 6"/>
      <path d="M4 69L46 52L82 60L130 25L165 37L213 9" fill="none" stroke="currentColor" stroke-width="3" stroke-linejoin="round"/>
      <circle v-for="pt in [[46,52],[82,60],[130,25],[165,37],[213,9]]" :key="pt[0]" :cx="pt[0]" :cy="pt[1]" r="4" fill="#0d5662" stroke="currentColor" stroke-width="2"/>
    </svg>
  </div>
  <p v-if="problem" role="alert" class="error">{{problem}}</p>
  <div class="cols">
    <form class="panel" @submit.prevent="submit">
      <div class="row"><h3>{{askMore?"补充条件":"查询问题"}}</h3><button type="button" class="link" :disabled="pending" @click="reset()">重新提问</button></div>
      <div v-if="imported" class="note">样本 {{imported.sample_id}} · {{imported.asr.model}} · {{imported.audio.condition}}<br>请核对术语和数值，并将记录改写为查询问题。<div v-for="reason in imported.review?.reasons" :key="reason">{{reason}}</div></div>
      <div v-if="askMore" class="note">{{original}}<br>{{result.message}} 仅可补充一次。</div>
      <textarea :key="String(askMore)" v-model="draft" :aria-label="askMore?'补充条件':'查询问题'" :placeholder="askMore?'例如，一号池，近30分钟':'请输入机加池查询问题'" :maxlength="askMore?120:200" :disabled="pending" rows="3" @keydown.enter.exact.prevent="!$event.isComposing && submit()" @input="editDraft"></textarea>
      <div class="row"><small>只读查询 · 规则解析</small><button :disabled="pending||!draft.trim()">{{pending?"查询中…":askMore?"提交补充":imported?"核对并查询":"提交查询"}}</button></div>
      <div v-if="!askMore" class="examples"><button v-for="q in examples" :key="q" type="button" :disabled="pending" @click="reset(q)">{{q}}</button></div>
    </form>
    <div class="panel output" aria-live="polite">
      <div class="row"><h3>查询结果</h3><small>{{result?.intent||"等待输入"}}</small></div>
      <template v-if="result">
        <p class="answer">{{result.message}}</p>
        <div v-if="series.length">
          <div class="row"><small>最低 {{bounds[0].toFixed(3)}} {{result.output.unit}}</small><small>最高 {{bounds[1].toFixed(3)}} {{result.output.unit}}</small></div>
          <svg class="plot" viewBox="0 0 500 125" role="img" aria-label="所选时间范围的指标趋势">
            <path d="M10 16H490M10 64H490M10 112H490" stroke="#dde9ea" stroke-dasharray="4 4"/>
            <polyline :points="path" fill="none" stroke="#087f7b" stroke-width="3" stroke-linejoin="round"/>
            <circle v-if="series.length===1" cx="10" cy="64" r="4" fill="#087f7b"/>
          </svg>
          <div class="row"><small>{{series[0][0].slice(11,16)}}</small><small>{{series.at(-1)[0].slice(11,16)}}</small></div>
        </div>
        <p v-if="askMore && original===examples[0]" class="hint">可补充“一号池，近30分钟”等缺少的条件。</p>
        <small>案例基准时间 {{result.ref.replace("T"," ").slice(0,19)}}</small>
        <details><summary>查看解析与数据来源</summary><pre>{{JSON.stringify(result,null,2)}}</pre></details>
      </template>
      <template v-else><div class="guide"><b>试试一次追问</b><p>先提交“查泥位趋势”，再补充“一号池，近30分钟”。</p><small>查询以当前案例的最后一条记录为基准，切换案例会清空结果。</small></div></template>
    </div>
  </div>
</section>
</template>
<style scoped>
.lab{font:14px/1.65 system-ui,sans-serif;color:#18364b}
.lab *{box-sizing:border-box}
.panel{padding:20px;background:white;border:1px solid #d9e5e7;border-radius:14px}
textarea{display:block;width:100%;resize:vertical}
button{font:inherit;cursor:pointer;background:#087f7b;color:white;padding:9px 14px;border:0;border-radius:8px}
button:disabled{opacity:.55;cursor:default}
.error{color:#92241e}
.intro,.row{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
.intro{margin-bottom:18px;background:linear-gradient(112deg,#10334a,#096c71);padding:25px 30px;border-radius:16px;color:white}
.intro small,.intro svg{color:#94e3d3}.intro svg{width:25%;max-width:225px}
.intro h2{font-size:26px;margin:6px 0}.intro p{margin:3px 0;color:#d4eeee}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:18px}.panel{min-width:0}
h3{font-size:17px;margin:0}.link{background:none;color:#087f7b;padding:2px}
textarea,input{background:#f8fbfb;color:#173849;border:1px solid #bfd2d6;border-radius:9px;padding:12px;font:inherit;min-width:0}
textarea{margin:15px 0 9px}
.examples{display:flex;gap:6px;flex-wrap:wrap;margin-top:18px}
.examples button{border:1px solid #d8e7e8;background:#f7fbfb;color:#385e6b;font-size:12px;padding:5px 9px;font-weight:500}
.guide,.note{padding:16px;border-radius:10px;background:#eff8f7;margin:18px 0;color:#245458}.guide p{margin:8px 0}
.note{background:#fff6de;color:#81591a}.answer{font-size:16px;font-weight:600;color:#075e5b}
.plot{width:100%;display:block}.hint{color:#516f83}details{margin-top:12px}summary{cursor:pointer;color:#087f7b}
pre{max-height:240px;overflow:auto;white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}
@media(max-width:780px){.cols{grid-template-columns:1fr;gap:0}.intro svg{display:none}.intro,.panel{padding:16px}.intro h2{font-size:22px}}
</style>
