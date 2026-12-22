// Build the T06 evidence workbook from one race snapshot. No database calls in Excel.
import fs from "node:fs/promises";
import { Workbook, SpreadsheetFile } from "@oai/artifact-tool";

const data = JSON.parse(await fs.readFile("input.json", "utf8"));
const wb = Workbook.create();
const [audit, calc, results, stops] = ["Audit", "Metrics", "Results", "Stops"].map(name => wb.worksheets.add(name));
const navy = "#172F51", blue = "#2A587B", coral = "#CB4536", ink = "#1A2F46";
const alpha = "ABCDEFGHIJKLMNOPQRSTUVWXYZ";
const font = {name:"Arial", size:10, color:ink};
const set = (sh, addr, value) => {sh.getRange(addr).values = [[value]];};
const formula = (sh, addr, value) => {sh.getRange(addr).formulas = [["="+value]];};
const sec = "0.0000", pct = "0.00%";
const lastResult = data.results.length + 5, lastStop = data.stops.length + 5;

function layout(sh, widths, rows, title, note) {
  const end = alpha[widths.length-1];
  sh.showGridLines = false;
  sh.getRange("A1:"+end+rows).format = {font, verticalAlignment:"center", rowHeight:18};
  widths.forEach((width,i)=>{ sh.getRange(alpha[i]+"1").format.columnWidthPx = width; });
  sh.getRange("A1").format.rowHeight = 7;
  set(sh, "A2", title);
  sh.getRange("A2:"+end+"2").format = {
    font:{...font,bold:true,size:15,color:navy}, rowHeight:26,
    borders:{bottom:{style:"thin",color:coral}}
  };
  set(sh, "A3", note);
  sh.getRange("A3:"+end+"3").format = {font:{...font, color:blue, italic:true},rowHeight:21};
}
function header(sh, row, labels, nRows) {
  const end = alpha[labels.length-1];
  const area = sh.getRange("A"+row+":"+end+row);
  area.values = [labels];
  area.format = {
    fill:navy, font:{...font,bold:true,color:"#FFFFFF"}, horizontalAlignment:"center",
    rowHeight:23, borders:{insideVertical:{style:"thin",color:"#FFFFFF"}}
  };
  for(let n=row+2;n<=row+nRows;n+=2) sh.getRange("A"+n+":"+end+n).format.fill = "#F0F5FA";
}
const source = "https://api.openf1.org/v1/";
layout(results,[203,158,68,80,68,68,68,70,70,85,74,74,114],lastResult,
       "Suzuka race results",source+"session_result?session_key=10006");
set(results, "A4","One row per entry from fact_result and dim_entry. Driver and team names come from the drivers feed.");
header(results,5,["Driver","Team","Car","Finish","DNS","DNF","DSQ","Start","Win","Podium","DNFs","DSQs","Status gap"],data.results.length);
results.getRange("A6:G"+lastResult).values = data.results;
results.getRange("H5:M5").format.fill = blue;
results.getRange("H6:M"+lastResult).formulas = data.results.map((_,idx)=>{
  const i=idx+6;
  return [
    '=IF(AND(ISLOGICAL(E@),E@=FALSE),1,0)',
    '=IF(AND(H@=1,D@=1,ISLOGICAL(G@),G@=FALSE),1,0)',
    '=IF(AND(H@=1,D@>=1,D@<=3,ISLOGICAL(G@),G@=FALSE),1,0)',
    '=IF(AND(H@=1,F@=TRUE),1,0)',
    '=IF(G@=TRUE,1,0)',
    '=IF(AND(ISLOGICAL(E@),ISLOGICAL(F@),ISLOGICAL(G@)),0,1)'
  ].map(f=>f.replaceAll("@",i));
});
results.freezePanes.freezeRows(5);

layout(stops,[205,158,65,60,194,121,98,418,118,105,106,96,77,93,115,124,124,114,118],lastStop,
       "Suzuka pit records",source+"pit?session_key=10006");
set(stops,"A4","One row per car and UTC timestamp from fact_stop and dim_entry. Exception tags use race control messages.");
header(stops,5,["Driver","Team","Car","Lap","Visit UTC","Stationary (s)","Lane (s)","Documented context",
       "Valid stop (s)","Valid lane (s)","First by team","Gap (s)","Slow","Excess (s)","Untagged flag",
       "McLaren stop (s)","McLaren lane (s)","Alpine stop (s)","Alpine lane (s)"],data.stops.length);
stops.getRange("I5:S5").format.fill = blue;
stops.getRange("A6:H"+lastStop).values = data.stops;
stops.getRange("E6:E"+lastStop).setNumberFormat("yyyy-mm-dd hh:mm:ss.000");
for(const range of ["F6:G","I6:J","L6:L","N6:N","P6:S"]) stops.getRange(range+lastStop).setNumberFormat("0.000");
stops.getRange("I6:S"+lastStop).formulas = data.stops.map((_,idx)=>[
  '=IF(F@>0,F@,"")',
  '=IF(G@>0,G@,"")',
  '=IF(AND(ISNUMBER(I@),B@<>"",COUNTIFS(B$6:B@,B@,F$6:F@,">0")=1),1,0)',
  '=IF(AND(ISNUMBER(I@),ISNUMBER(Metrics!$B$5)),I@-Metrics!$B$5,"")',
  '=IF(ISNUMBER(L@),IF(I@>Metrics!$B$5+Metrics!$B$4,1,0),"")',
  '=IF(ISNUMBER(L@),MAX(0,L@),"")',
  '=IF(H@="",M@,"")',
  '=IF(B@=Metrics!$C$7,I@,"")',
  '=IF(B@=Metrics!$C$7,J@,"")',
  '=IF(B@=Metrics!$D$7,I@,"")',
  '=IF(B@=Metrics!$D$7,J@,"")'
].map(f=>f.replaceAll("@",idx+6)));
stops.freezePanes.freezeRows(5);

const metrics = [
  ["starts","Starts","0"],
  ["wins","Wins","0"],
  ["podiums","Podiums","0"],
  ["dnfs","DNFs","0"],
  ["dsqs","Disqualifications","0"],
  ["podium_rate","Podium rate",pct],
  ["dnf_rate","DNF rate",pct],
  ["total","Pit visits","0"],
  ["usable","Valid stationary stops","0"],
  ["median_s","Median stationary (s)",sec],
  ["p95_s","P95 stationary (s)",sec],
  ["lane_s","Median lane (s)",sec],
  ["benchmark","Field benchmark (s)",sec],
  ["comparable","Comparable stops","0"],
  ["slow","Slow stops","0"],
  ["slow_rate","Slow-stop rate",pct],
  ["excess_s","Excess time (s)",sec],
  ["adjusted_rate","Slow rate without tagged stops",pct],
];
const teams = ["All teams", "McLaren", "Alpine"];
layout(calc,[232,129,129,129,20,494],25,"Results and pit calculations",
       "Suzuka, 6 April 2025. All three selections use the same race benchmark.");
set(calc,"A4","Strict gap threshold (s)");
set(calc,"B4",1);
calc.getRange("B4:B5").setNumberFormat("0.00");
set(calc,"A5","Field benchmark (s)");
formula(calc,"B5",'IF(AND(COUNT(Stops!I6:I'+lastStop+')>=10,B6>=3),MEDIAN(Stops!I6:I'+lastStop+'),"")');
set(calc,"A6","Teams with a valid stop");
formula(calc,"B6",'SUM(Stops!K6:K'+lastStop+')');
header(calc,7,["Metric",...teams],18);
calc.getRange("A8:A25").values=metrics.map(m=>[m[1]]);
set(calc,"F7","Calculation notes");
calc.getRange("F7").format.font = {...font,bold:true,color:navy};
for(const [row,text] of [
  [8,"Only an explicit DNS of false counts as a start."],
  [9,"Disqualified entries cannot earn a win or podium."],
  [13,"Starts are the denominator for both outcome rates."],
  [16,"Only positive stationary durations qualify."],
  [18,"PERCENTILE uses continuous interpolation."],
  [19,"Lane timing includes travel through the pits."],
  [20,"The median requires ten stops from at least three teams."],
  [21,"A comparison requires both a valid stop and a benchmark."],
  [22,"Equal gaps at the threshold do not count as slow."],
  [24,"All positive gaps contribute, even below the flag threshold."],
  [25,"Exclude documented events while keeping the full field median."]
]) set(calc,"F"+row,text);
const rr = c => "Results!$"+c+"$6:$"+c+"$"+lastResult;
const ss = c => "Stops!$"+c+"$6:$"+c+"$"+lastStop;
for(let k=0;k<3;k++){
  const col="BCD"[k], criterion=col+"$7";
  const time=ss("IPR"[k]), lane=ss("JQS"[k]);
  const sum = c=>k?'SUMIFS('+ss(c)+','+ss("B")+','+criterion+')':'SUM('+ss(c)+')';
  const untagged = k?'COUNTIFS('+ss("B")+','+criterion+','+ss("O")+',0)+COUNTIFS('+ss("B")+','+criterion+','+ss("O")+',1)':'COUNT('+ss("O")+')';
  const forms = [
    ...Array.from("HIJKL",c=>k?'SUMIFS('+rr(c)+','+rr("B")+','+criterion+')':'SUM('+rr(c)+')'),
    'IF(@8>0,@10/@8,"")',
    'IF(@8>0,@11/@8,"")',
    k?'COUNTIFS('+ss("B")+','+criterion+')':'COUNT('+ss("C")+')',
    'COUNT('+time+')',
    'IF(@16>0,MEDIAN('+time+'),"")',
    'IF(@16>0,PERCENTILE('+time+',0.95),"")',
    'IF(COUNT('+lane+')>0,MEDIAN('+lane+'),"")',
    '$B$5',
    'IF(ISNUMBER(@20),@16,0)',
    sum("M"),
    'IF(@21>0,@22/@21,"")',
    'IF(@21>0,'+sum("N")+',"")',
    'IF(('+untagged+')>0,'+sum("O")+'/('+untagged+'),"")'
  ];
  calc.getRange(col+"8:"+col+"25").formulas=forms.map(f=>["="+f.replaceAll("@",col)]);
}
metrics.forEach(([,,fmt],i)=>calc.getRange("B"+(i+8)+":D"+(i+8)).setNumberFormat(fmt));
layout(audit,[133,236,132,132,130,117],61,
       "ApexIQ   Suzuka 2025 reconciliation",
       "Session 10006     Run "+data.run+"     SQL reference v_scorecard");
audit.tabColor=navy;
set(audit,"A4","Excel minus SQL. Counts must match exactly. Timing tolerance is 0.01 s and rate tolerance is 0.000000001.");
set(audit,"A5","Checks passed");
formula(audit,"B5",'COUNTIFS(F8:F61,"PASS")');
audit.getRange("B5").setNumberFormat('0" of 54"');
audit.getRange("A5:B5").format.font={...font,bold:true,color:blue};
set(audit,"C5","    Excel and SQL only. Power BI is checked separately.");
audit.getRange("A6").format.rowHeight=6;
header(audit,7,["Selection","Metric","SQL expected","Excel actual","Difference","Status"],54);
audit.freezePanes.freezeRows(7);
teams.forEach((team,k)=>{
  let first=8+18*k, last=first+17;
  const col="BCD"[k];
  audit.getRange("A"+first+":C"+last).values = metrics.map(([id,label])=>[team,label,data.rows[k][id]]);
  audit.getRange("D"+first+":F"+last).formulas=metrics.map(([,,fmt],i)=>{
    const n=first+i, tol=fmt===sec?"0.01":fmt===pct?"1E-9":"0";
    audit.getRange("C"+n+":E"+n).setNumberFormat(fmt);
    return [
      "=Metrics!"+col+(8+i),
      '=IF(COUNT(C@:D@)=2,D@-C@,"")'.replaceAll("@",n),
      ('=IF(ISNUMBER(E@),IF(ABS(E@)<='+tol+',"PASS","FAIL"),"REVIEW")').replaceAll("@",n)
    ];
  });
  audit.getRange("A"+first+":F"+first).format.borders={top:{style:"thin",color:blue}};
  audit.getRange("A"+first+":A"+last).format.font={...font,bold:true,color:k===1?"#994812":k===2?"#1A598C":blue};
});
audit.getRange("F8:F61").conditionalFormats.addCustom('=F8<>"PASS"',{fill:"#FFE2DD",font:{bold:true,color:"#9A2E1E"}});

wb.recalculate();
const values = audit.getRange("A8:F61").values;
const failed = values.filter(line=>line[5]!=="PASS");
console.log("Unexpected comparisons",failed);
console.log((await wb.inspect({kind:"table",range:"Audit!A8:F9",include:"values,formulas",tableMaxRows:2,tableMaxCols:6,maxChars:600})).ndjson);
console.log((await wb.inspect({kind:"match",searchTerm:"#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!",options:{useRegex:true,maxResults:8},maxChars:600})).ndjson);
for(const [sh,range] of [[audit,"A1:F25"],[calc,"A1:F25"],[results,"A1:M11"],[stops,"A1:S13"]]){
  const preview=await wb.render({sheetName:sh.name,range,scale:1,format:"png"});
  await fs.writeFile(sh.name+".png",new Uint8Array(await preview.arrayBuffer()));
}
if(failed.length) throw Error("Review discrepancies before release");
const report = {session_key:10006, expected:"v_scorecard",actual:"Excel formulas",passed:values.length,
    comparisons:values.map(([team,,expected,actual,difference,status],i)=>({team,metric:metrics[i%18][0],expected,actual,difference,status}))};
await fs.writeFile("comparison.json",JSON.stringify(report));
await (await SpreadsheetFile.exportXlsx(wb)).save("Suzuka.xlsx");
