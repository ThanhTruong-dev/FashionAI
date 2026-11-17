import { createRoot } from "react-dom/client";
import TryOn2DModal from "../src/components/recommendation/TryOn2DModal";
import apiClient from "../src/services/api";
import "../src/index.css";
const repo=import.meta.env.QA_REPO_ROOT;
apiClient.defaults.baseURL="/api/v1";
window.addEventListener("unhandledrejection",e=>{document.documentElement.dataset.qaError=String(e.reason?.message||e.reason);});
const status=(await apiClient.get('/recommendations/try-on-2d/status')).data;
if(status.validation_metrics?.local_runtime_configured!==true) throw Error('Live QA refuses external processing');
const personBytes=await (await fetch(`/@fs/${repo}/ai-service/uploads/body.jpg`)).blob();
const person=new File([personBytes],"person.png",{type:"image/png"});
createRoot(document.getElementById('root')).render(<TryOn2DModal isOpen onClose={()=>{}} initialPersonImage={person} outfit={{id:'live-local-fashn',title:'LOGG Malta dress',category:'dress',image:'http://127.0.0.1:8000/v1/hm-images/0798969001.jpg'}} />);
let clicked=false;
const timer=setInterval(()=>{
 const button=[...document.querySelectorAll('button')].find(b=>b.textContent.trim()==='Tạo ảnh mặc thử');
 if(!clicked && button && !button.disabled){clicked=true;button.click();}
 const result=document.querySelector('img[alt="Ảnh mặc thử 2D"]');
 const text=document.body.innerText;
 if(result || /Bước\s*\d+\s*\/\s*20/.test(text) || text.includes('Đang nạp mô hình') || text.includes('Đang tải mô hình')) {
   document.documentElement.dataset.qaReady='true';document.documentElement.dataset.qaText=text;
 }
 if(document.querySelector('[role="alert"]')){document.documentElement.dataset.qaError=document.querySelector('[role="alert"]').textContent;clearInterval(timer);}
},300);
