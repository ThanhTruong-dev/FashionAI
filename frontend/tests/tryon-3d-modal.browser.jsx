import { createRoot } from "react-dom/client";
import TryOn3DModal from "../src/components/recommendation/TryOn3DModal";
import apiClient from "../src/services/api";
import "../src/index.css";
const repo = import.meta.env.QA_REPO_ROOT;
const query = new URLSearchParams(location.search);
const phase = query.get("phase") === "before" ? "before" : "after";
const garment = query.get("garment") === "teis" ? "teis" : "malta";
const product = query.get("product") || (garment === "teis" ? "0823939001" : "0798969001");
const fixture = query.has("aligned") ? `tryon-generative-upgrade/atlas-alignment/${product}.json` : `tryon-3d-sleeves/${phase}-${garment}.json`;
const data = await (await fetch(`/@fs/${repo}/artifacts/local-test/${fixture}`)).json();
apiClient.defaults.adapter = async (config) => ({ data, status: 200, statusText: "OK", headers: {}, config });
createRoot(document.getElementById("root")).render(<TryOn3DModal isOpen onClose={() => {}} outfit={{id:garment,title:garment === "malta" ? "LOGG Malta dress" : "Teis dress",image:`/@fs/${repo}/ai-service/datasets/recommendation_body_shape_v1/images/${product}.jpg`,category:"dress"}} />);
const timer=setInterval(() => {
 const viewer=window.__tryOn3DViewer;
 if(viewer?.isReady() && viewer.getAppliedCount()>0){
  document.documentElement.dataset.qaReady="true";
  document.documentElement.dataset.params=JSON.stringify(viewer.getStructuralParams());
  clearInterval(timer);
 }
},100);
