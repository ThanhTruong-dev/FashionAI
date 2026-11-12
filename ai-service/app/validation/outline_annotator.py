"""Optional Tkinter manual reference editor. Does not load YOLO or predictions."""

import math

from PIL import ImageTk, Image

from app.validation.outline_dataset import (
    ANCHORS, LEVELS, image_fingerprint, load_manifest, local_path,
    manual_levels, utc_now, write_json,
)
from app.utils.image_utils import load_image


def annotate(root,image_id,reviewer_id,output_path=None):
    import tkinter as tk
    from tkinter import messagebox

    items = [i for i in load_manifest(root)["items"] if i.get("image_id")==image_id]
    if len(items)!=1:
        raise ValueError("Expected one registered image_id.")
    item = items[0]
    if item.get("image_kind")!="real_photo" or item.get("source",{}).get("rights_status")!="confirmed":
        raise ValueError("Confirm real-photo provenance and usage permission before annotation.")
    source = local_path(root,item["image_path"])
    destination = local_path(root,output_path or item["annotation_path"])
    if not destination.is_relative_to(root/"annotations") or destination.exists():
        raise ValueError("Use a new path inside annotations; existing references are never overwritten.")
    image,info = load_image(source),image_fingerprint(source)
    window = tk.Tk()
    window.title(f"Model 2.2 — tham chiếu thủ công — {image_id}")
    prompt = tk.StringVar()
    tk.Label(window,textvariable=prompt,wraplength=950,font=("Arial",11),justify="left").pack(fill="x",padx=8,pady=8)
    controls = tk.Frame(window)
    controls.pack(fill="x")
    quality = tk.StringVar(value="uncertain")
    tk.Label(controls,text="Đường viền/mốc có rõ không?").pack(side="left")
    tk.Radiobutton(controls,text="Chưa chắc",variable=quality,value="uncertain").pack(side="left")
    tk.Radiobutton(controls,text="Rõ (đã kiểm tra)",variable=quality,value="clear").pack(side="left")
    frame = tk.Frame(window)
    frame.pack(fill="both",expand=True)
    canvas = tk.Canvas(frame,width=1000,height=700,bg="#202733")
    horizontal,vertical = tk.Scrollbar(frame,orient="horizontal"),tk.Scrollbar(frame,orient="vertical")
    canvas.configure(xscrollcommand=horizontal.set,yscrollcommand=vertical.set)
    horizontal.configure(command=canvas.xview)
    vertical.configure(command=canvas.yview)
    canvas.grid(row=0,column=0,sticky="nsew")
    vertical.grid(row=0,column=1,sticky="ns")
    horizontal.grid(row=1,column=0,sticky="ew")
    frame.rowconfigure(0,weight=1)
    frame.columnconfigure(0,weight=1)
    points = []
    scale = min(1.,1000/image.width,700/image.height)
    max_scale = min(2.,math.sqrt(20_000_000/(image.width*image.height)))
    names = ["vai bên trái ảnh","vai bên phải ảnh","hông bên trái ảnh","hông bên phải ảnh",
             "mép trái đường viền vai proxy","mép phải đường viền vai proxy",
             "mép trái đường viền eo proxy","mép phải đường viền eo proxy",
             "mép trái đường viền hông proxy","mép phải đường viền hông proxy"]
    photo = None

    def repaint():
        nonlocal photo
        display = image.resize((max(1,round(image.width*scale)),max(1,round(image.height*scale))),Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(display)
        canvas.delete("all")
        canvas.create_image(0,0,image=photo,anchor="nw")
        canvas.configure(scrollregion=(0,0,display.width,display.height))
        if len(points)>=4:
            levels,_ = manual_levels(dict(zip(ANCHORS,points[:4])))
            for name,y in levels.items():
                canvas.create_line(0,y*scale,display.width,y*scale,fill="#ffcc66",dash=(5,4))
                canvas.create_text(5,y*scale-8,text=name,anchor="w",fill="#ffcc66")
        for x,y in points:
            canvas.create_oval(x*scale-4,y*scale-4,x*scale+4,y*scale+4,fill="#ff6688",outline="white")
        instruction = f"Bấm: {names[len(points)]}" if len(points)<10 else "Đủ 10 điểm. Kiểm tra chất lượng rồi bấm S để lưu."
        prompt.set(instruction+"\nTrái/phải theo ảnh. Điểm 5–10 tự bám dải từ mốc thủ công. Không suy đoán cơ thể dưới áo. "
                   "Backspace: hoàn tác; +/-: zoom; thanh cuộn: di chuyển; Esc: thoát không lưu.")

    def click(event):
        if len(points)>=10:
            return
        x,y = canvas.canvasx(event.x)/scale,canvas.canvasy(event.y)/scale
        if not 0<=x<image.width or not 0<=y<image.height:
            return
        if len(points)>=4:
            levels,_ = manual_levels(dict(zip(ANCHORS,points[:4])))
            y = levels[LEVELS[(len(points)-4)//2]]
            if len(points)%2==1 and x<=points[-1][0]:
                messagebox.showerror("Mép ảnh","Mép phải phải nằm bên phải mép trái.")
                return
        points.append([round(x,3),round(y,3)])
        if len(points)==4:
            try:
                manual_levels(dict(zip(ANCHORS,points)))
            except ValueError as exc:
                points.pop()
                messagebox.showerror("Mốc thủ công",str(exc))
        repaint()

    def undo(event=None):
        if points:
            points.pop()
        repaint()

    def zoom(factor):
        nonlocal scale
        scale = max(.05,min(max_scale,scale*factor))
        repaint()

    def save(event=None):
        if len(points)!=10:
            messagebox.showerror("Chưa đủ","Cần 4 mốc và 6 mép đường viền.")
            return
        if image_fingerprint(source)["file_sha256"]!=info["file_sha256"]:
            messagebox.showerror("Ảnh đã đổi","Không lưu tọa độ lên một ảnh nguồn đã thay đổi.")
            return
        anchors = dict(zip(ANCHORS,points[:4]))
        levels,_ = manual_levels(anchors)
        sections = {name:{"y":levels[name],"left_x":points[4+2*i][0],"right_x":points[5+2*i][0]}
                    for i,name in enumerate(LEVELS)}
        annotation = {"schema_version":1,"protocol":"visible_outline_proxy_v2",
            "reference_kind":"visible_clothing_outline_not_anatomical_body","image_id":image_id,
            "file_sha256":info["file_sha256"],"image_size":{"width":image.width,"height":image.height},
            "reviewer_id":reviewer_id,"reviewed_at":utc_now(),"boundary_quality":quality.get(),
            "anchors":anchors,"sections":sections,"person_mask_path":"",
            "notes":"Marked from EXIF-corrected original, without model overlay. No anatomical label."}
        try:
            write_json(destination,annotation)
        except (ValueError,OSError) as exc:
            messagebox.showerror("Không lưu được",str(exc))
            return
        print(f"Saved manual reference: {destination}")
        window.destroy()

    canvas.bind("<Button-1>",click)
    window.bind("<BackSpace>",undo)
    window.bind("<plus>",lambda event:zoom(1.25))
    window.bind("<equal>",lambda event:zoom(1.25))
    window.bind("<minus>",lambda event:zoom(.8))
    window.bind("<s>",save)
    window.bind("<Escape>",lambda event:window.destroy())
    repaint()
    window.mainloop()
