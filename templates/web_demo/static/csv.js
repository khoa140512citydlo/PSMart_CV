// Internal identifiers and numeric measurements only. Never include the uploaded filename.
export function downloadCSV(name,rows){
  const quote=v=>'"'+String(v??'').replaceAll('"','""')+'"';
  const csv=rows.map(row=>row.map(quote).join(',')).join('\r\n');
  const link=document.createElement('a');
  link.download=name;
  link.href=URL.createObjectURL(new Blob(['\uFEFF',csv],{type:'text/csv;charset=utf-8'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),30000);
}
