"""Publication figures for the sealed V3.1 study. Never loads models or raw photos."""
from math import ceil, isfinite
from statistics import mean, stdev

from ..bootstrap import configure, project_path


MODELS = {
    "ssdlite": "SSDLite320", "yolo11n": "YOLO11n", "yolo11s": "YOLO11s", "yolo26n": "YOLO26n",
}
ARMS = {
    "E0": "Cấu hình V3", "E1": "Duyệt đủ ảnh", "E2a": "Warmup 3 epoch", "E2b": "Lịch cosine",
    "E3": "Thử lại biến đổi", "E4": "Gấp đôi weight decay", "E5": "Tăng trọng số G2",
    "E6": "Giữ cỡ khe nhỏ", "E7": "Kết hợp",
}
W, H, LEFT, RIGHT = 1200, 760, 48, 1152
INK, MUTED, RULE = "#102f31", "#456162", "#d2dedd"
DARK, TEAL, RED = "#0b3634", "#00745d", "#b34727"
MODEL_COLORS = ("#526a77", TEAL, "#146b93", "#926124")
TINT, SHADE, WHITE = "#e3f3ec", "#f2f6f5", "#ffffff"
NA = "—"


def _number(n, places=2, signed=False):
    if n is None:
        return NA
    if not isfinite(n):
        raise ValueError("Non-finite measurement in V3.1 report")
    s = format(n, ("+" if signed and n else "") + f".{places}f")
    return s.replace(".", ",").replace("-", "−")


def _pct(n):
    return NA if n is None else _number(n * 100) + "%"


def _delta(a, b):
    if a is None or b is None:
        return NA
    delta = 100 * (a - b)
    if 0 < abs(delta) < .00005:
        return "≈0,00"
    if 0 < abs(delta) < .005:
        return _number(delta,4,signed=True)
    return _number(delta, signed=True)


def _frac(m):
    return f"{m['tp']}/{m['support']}" if m["support"] else NA


def _positive_limit(v, step=5):
    return max(step, step * ceil(v / step))


class _Page:
    """Use point coordinates from the top left so PDF and PNG share one layout."""

    def __init__(self, study, n, total):
        from matplotlib.figure import Figure
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        self.fig = Figure(figsize=(W/72, H/72), dpi=108, facecolor=WHITE)
        FigureCanvasAgg(self.fig)
        self.study = study
        self.entries = [study["models"][k] for k in MODELS]
        self.classes = study["class_names"]
        self.text(LEFT, 30, "PS MART    /    Shelf AI", 13, TEAL, bold=True)
        self.text(239, 30, "Policenta v15   ·   Dữ liệu V3   /   Huấn luyện V3.1", 12, MUTED)
        self.text(RIGHT, 30, f"{n:02}    /    {total:02}", 12, INK, "right", True)
        self.rect(LEFT, 46, RIGHT-LEFT, 1, RULE)

    def text(self, x, y, value, size=13, color=INK, align="left", bold=False, width=None):
        if width:
            from matplotlib.font_manager import FontProperties
            from matplotlib.textpath import TextToPath
            prop = FontProperties(family="DejaVu Sans", weight="bold" if bold else "normal", size=size)
            actual = TextToPath().get_text_width_height_descent(str(value), prop, False)[0]
            if actual > width:
                size *= width / actual
        self.fig.text(x/W, 1-y/H, str(value), va="center", ha=align, fontsize=size,
                      weight="bold" if bold else "normal", color=color, zorder=5)

    def rect(self, x, y, width, height, color):
        from matplotlib.patches import Rectangle
        self.fig.add_artist(Rectangle((x/W, 1-(y+height)/H), width/W, height/H,
                                     transform=self.fig.transFigure, facecolor=color,
                                     linewidth=0, edgecolor="none", zorder=0))

    def axes(self, x, y, width, height):
        ax = self.fig.add_axes([x/W, 1-(y+height)/H, width/W, height/H])
        ax.set_axisbelow(True)
        ax.grid(True, axis="y", color=RULE, linewidth=.7)
        ax.tick_params(labelsize=10, colors=MUTED, length=0, pad=5)
        for side, spine in ax.spines.items():
            spine.set_visible(side == "bottom")
            spine.set_color(RULE)
        return ax

    def heading(self, title, sub):
        self.text(LEFT, 81, title, 26, DARK, bold=True, width=1100)
        self.text(LEFT, 117, sub, 14, MUTED, width=1100)

    def foot(self, one, two):
        self.rect(LEFT, 681, RIGHT-LEFT, 1, RULE)
        self.text(LEFT, 705, one, 12.5, INK, width=1100)
        self.text(LEFT, 730, two, 12, MUTED, width=1100)

    def section(self, y, title, detail=""):
        self.text(LEFT, y, title, 16, DARK, bold=True)
        self.text(RIGHT, y, detail, 12, MUTED, "right")

    def table(self, top, widths, header, data, *, height=36, left=1, tint=(), focus=(), size=13):
        """Columns use relative widths. Distinct labels carry every color distinction."""
        unit = (RIGHT - LEFT) / sum(widths)
        for i, values in enumerate([header, *data]):
            y = top + i*height
            self.rect(LEFT, y, RIGHT-LEFT, height, DARK if not i else
                      TINT if i-1 in focus else SHADE if i % 2 else WHITE)
            x = LEFT
            for j, (cell, span) in enumerate(zip(values, widths, strict=True)):
                w = unit * span
                if i and j in tint:
                    self.rect(x, y, w, height, "#cdf0e3" if i-1 in focus else TINT)
                color = WHITE if not i else TEAL if j in tint or i-1 in focus else INK
                self.text(x+11 if j<left else x+w-11, y+height/2, cell, size if i else 11.7, color,
                          "left" if j<left else "right", not i or j==0 or j in tint, width=w-22)
                x += w
            self.rect(LEFT, y+height-.55, RIGHT-LEFT, .55, RULE)

    def bars(self, x, y, title, data):
        self.text(x, y, title, 16, DARK, bold=True)
        limit = _positive_limit(100*max((v for v in data if v is not None), default=0), 10)
        self.text(x+525, y, f"0 – {limit}%", 11, MUTED, "right")
        for i, (name,v) in enumerate(zip(MODELS.values(),data,strict=True)):
            cy = y+41+43*i
            self.text(x,cy,name,13,INK,bold=True)
            self.rect(x+115,cy-8,333,16,SHADE)
            if v is not None:
                self.rect(x+115,cy-8,333*100*v/limit,16,MODEL_COLORS[i])
            self.text(x+525,cy,_pct(v),13,INK,"right",True)


def _comparison(p):
    ms = [r["test"] for r in p.entries]
    n = ms[0]["evaluated_images"]
    g1 = p.classes[0]
    p.heading("Bốn mô hình phát hiện khoảng trống",
              f"Test   /   {n} ảnh được chấm   ·   {ms[0]['support']} khung   ·   Seed 42   ·   Ngưỡng từng mô hình chọn trên validation")
    p.bars(48,167,"mAP50–95", [m["map50_95"] for m in ms])
    p.bars(627,167,"F1 gộp ba lớp", [m["f1"] for m in ms])
    p.rect(LEFT,388,RIGHT-LEFT,1,RULE)
    p.bars(48,424,"Recall G1 · Trống thật", [m["per_class"][g1]["recall"] for m in ms])
    p.bars(627,424,"Recall G1 hẹp", [m["g1_narrow"]["recall"] for m in ms])
    model = MODELS[p.study["default_model"]]
    p.foot(f"{model} được chọn để trình diễn theo validation. SSDLite320 là mốc so sánh giữa các mô hình.",
           "Mỗi biểu đồ có thang riêng, bắt đầu từ 0. Test đã dùng ở V2 và V3, nên các số đo chỉ có giá trị đối chiếu trên tập này.")


def _quality(p):
    p.heading("Chất lượng phát hiện và khả năng khái quát",
              "Seed 42   /   AP dùng danh sách ứng viên trước lọc. Precision, Recall và F1 gộp số khung của ba lớp ở IoU 0,50.")
    p.section(161,"Chất lượng trên test", "TP đúng  ·  FP báo nhầm  ·  FN bỏ sót")
    rows, gaps = [], []
    for name,r in zip(MODELS.values(),p.entries):
        m = r["test"]
        rows.append([name,*[_pct(m[k]) for k in ("map50","map50_95","precision","recall","f1")],
                     m["tp"],m["fp"],m["fn"]])
        train, val, test = (r[k]["map50_95"] for k in ("train","validation","test"))
        gaps.append([name, f"{r['best_epoch']}/{r['epochs']}", _number(r["threshold"],6),
                     _pct(train),_pct(val),_pct(test),_delta(train,val),_delta(test,val)])
    p.table(183,[170,125,143,137,112,112,80,80,80],
            ["Mô hình","mAP50","mAP50–95","Precision","Recall","F1","TP","FP","FN"], rows, tint=(2,))
    p.section(414,"mAP50–95 theo tập dữ liệu", "Hai cột cuối tính bằng điểm phần trăm")
    p.table(435,[161,125,133,115,124,113,150,147],
            ["Mô hình","Epoch tốt","Ngưỡng","Train","Validation","Test","Train − val","Test − val"],gaps,
            tint=(4,))
    p.foot("Train được đo trên 612 ảnh gốc đủ điều kiện, mỗi ảnh một lần và tắt biến đổi. Validation có 179 ảnh được chấm.",
           "Chênh lệch lớn có thể liên quan đến học quá khớp hoặc khác biệt cảnh. Cần xem thêm điểm từng lớp trước khi kết luận.")


def _classes(p):
    p.heading("Kết quả riêng của từng lớp", "Test   /   Seed 42   ·   Một ngưỡng chung cho ba lớp của mỗi mô hình   ·   Chỉ G1 tạo gợi ý kiểm tra kệ")
    data = []
    for cls in p.classes:
        for name,r in zip(MODELS.values(),p.entries):
            s = r["test"]["per_class"][cls]
            data.append([cls, name, s["support"], *[_pct(s[k]) for k in
                         ("map50","map50_95","precision","recall","f1")],s["tp"],s["fp"],s["fn"]])
    p.table(153,[168,136,72,95,115,112,96,96,70,70,70],
            ["Lớp","Mô hình","Nhãn","AP50","AP50–95","Precision","Recall","F1","TP","FP","FN"],
            data, height=38,left=2,tint=(6,),size=12.4)
    for i in (5,9):
        p.rect(LEFT,153+38*i-1,RIGHT-LEFT,2,"#91afa7")
    p.foot("Recall là tỷ lệ khung chuẩn được tìm đúng cả vị trí lẫn lớp. Precision là tỷ lệ khung dự đoán ghép đúng.",
           "Dấu — biểu thị chỉ số không xác định, chẳng hạn Precision khi không có dự đoán. Ít khung chuẩn khiến tỷ lệ dễ dao động.")


def _g1_errors(p):
    cls = p.classes[0]
    g = [r["test"]["per_class"][cls] for r in p.entries]
    p.heading("Cảnh báo khoảng trống thật",
              f"Test   /   G1   ·   {g[0]['support']} khung chuẩn   ·   Ngưỡng tối ưu F1 gộp của từng mô hình trên validation")
    mid = 665
    limit = _positive_limit(max(m[k] for m in g for k in ("fp","fn")),50)
    p.text(mid-35,166,"Báo nhầm  ·  FP",15,RED,"right",True)
    p.text(mid+35,166,"Bỏ sót  ·  FN",15,TEAL,bold=True)
    p.rect(mid-1,193,2,213,RULE)
    rows = []
    for i,(name,s,m) in enumerate(zip(MODELS.values(),g,p.entries)):
        cy=222+50*i
        p.text(LEFT,cy,name,14,INK,bold=True)
        for sign,k,color,align in ((-1,"fp",RED,"right"),(1,"fn",TEAL,"left")):
            width = s[k]*407/limit
            p.rect(mid+min(sign*width,0),cy-10,width,20,color)
            p.text(mid+sign*(width+9),cy,s[k],13,color,align,True)
        n=m["test"]["g1_narrow"]
        rows.append([name,_frac(s),_pct(s["precision"]),_pct(s["recall"]),_pct(s["f1"]),_frac(n),_pct(n["recall"])])
    p.section(437,"Định vị đúng G1 ở IoU 0,50", "Khung đúng / khung chuẩn")
    p.table(457,[167,147,144,132,110,165,161],
            ["Mô hình","Đúng G1","Precision","Recall","F1","Đúng G1 hẹp","Recall hẹp"],rows,tint=(6,))
    p.foot("Hai phía dùng cùng thang đếm khung. Ít báo nhầm có thể đi kèm nhiều bỏ sót. Khung hẹp có cạnh ngắn dưới 32 px khi quy về 640 px.",
           "G1 là tín hiệu cần kiểm tra tại kệ. Chưa có ảnh âm toàn cảnh được xác nhận để đo báo nhầm trên kệ không có mục tiêu.")

def _confusion(p):
    p.heading("Ma trận định vị và phân loại",
              "Test   /   Hàng là nhãn chuẩn, cột là dự đoán   ·   Ghép theo vị trí ở IoU 0,50 trước khi xét lớp")
    for n,(name,r) in enumerate(zip(MODELS.values(),p.entries)):
        x, y = 48+(n%2)*575, 160+(n//2)*258
        p.text(x,y,name,15,DARK,bold=True)
        labels = ("G1","G2","G3","Nền")
        for i,code in enumerate(labels):
            p.text(x+116+114*i,y+30,code,12,MUTED,"center",True)
        for i,row in enumerate(r["matrix"]):
            cy=y+66+42*i
            p.text(x,cy,labels[i],12,MUTED,bold=True)
            denom=sum(k for k in row if k is not None)
            for j,k in enumerate(row):
                cx=x+116+114*j
                fill, text = SHADE, INK
                if k:
                    fill, text = (TEAL,WHITE) if i==j else ("#f9e4d8",RED)
                p.rect(cx-56,cy-20,112,40,fill)
                p.text(cx,cy-6 if denom and k is not None else cy,NA if k is None else k,13,text,"center",True)
                if denom and k is not None:
                    p.text(cx,cy+10,_number(100*k/denom,1)+"%",10,text,"center")
    p.foot("Tỷ lệ tính theo hàng. Cột nền là nhãn không ghép được, hàng nền là dự đoán không ghép được. Không đo ô nền–nền.",
           "Lỗi nhầm lớp nằm ngoài đường chéo. Ghép vị trí độc lập với lớp có thể cho số khớp khác phép chấm TP theo từng lớp.")


def _latency(p):
    from matplotlib.ticker import FuncFormatter, MaxNLocator

    p.heading("Chất lượng và độ trễ trên mỗi ảnh",
              "Trục dọc là mAP50–95 test. Trục ngang là trung vị từ đọc ảnh JPEG đến trả khung trên 40 ảnh validation, batch 1.")
    ax=p.axes(109,168,497,208)
    points=[(r["latency"]["end_to_end_ms"]["median"],100*r["test"]["map50_95"]) for r in p.entries]
    ax.set(xlim=(0,_positive_limit(max(x for x,_ in points)*1.10,5)),
           ylim=(0,_positive_limit(max(y for _,y in points)*1.10,5)))
    ax.set_xlabel("Thời gian xử lý toàn ảnh (ms)",fontsize=11,color=MUTED)
    ax.set_ylabel("mAP50–95 (%)",fontsize=11,color=MUTED)
    ax.grid(True,axis="x",color=RULE,linewidth=.7)
    for axis in (ax.xaxis,ax.yaxis):
        axis.set_major_locator(MaxNLocator(nbins=6,integer=True))
        axis.set_major_formatter(FuncFormatter(lambda v,_: _number(v,0)))
    rows = []
    for i,((x,y),name,r) in enumerate(zip(points,MODELS.values(),p.entries)):
        color=MODEL_COLORS[i]
        ax.scatter(x,y,s=124,color=color,marker=("s","o","D","^")[i],edgecolor=WHITE,linewidth=1,zorder=4)
        cy=191+42*i
        p.text(688,cy,("■","●","◆","▲")[i],16,color,"center")
        p.text(710,cy,name,14,INK,bold=True)
        p.text(987,cy,_number(x)+" ms",14,INK,"right")
        p.text(RIGHT,cy,_number(y)+"%",14,INK,"right",True)
        latency=r["latency"]
        rows.append([name,*[_number(latency[k][q]) for k in ("model_ms","end_to_end_ms") for q in ("median","p95")],
                     _number(r["minutes"],1),_number(r["vram_mib"],0),_number(r["checkpoint_mib"],1)])
    p.rect(681,349,471,1,RULE)
    p.text(681,372,"Điểm càng cao, mAP càng lớn.",12,MUTED)
    p.text(681,393,"Điểm càng gần trục dọc, độ trễ càng thấp.",12,MUTED)
    p.section(453,"Thời gian và tài nguyên", "P50 và P95 tính bằng ms   ·   VRAM và tệp trọng số tính bằng MiB")
    p.table(473,[153,134,134,134,134,130,131,125],
            ["Mô hình","Mạng P50","Mạng P95","Ảnh P50","Ảnh P95","Phút train","VRAM đỉnh","Trọng số"],
            rows,height=35,tint=(3,))
    p.foot("Cùng GPU, FP32, đồng bộ CUDA. Chạy nóng 5 ảnh đầu hai lượt. Đo 40 ảnh theo cùng thứ tự. P95 là phân vị 95%.",
           "Thời gian mạng gồm hậu xử lý riêng. Xử lý toàn ảnh gồm nạp JPEG, tiền xử lý, suy luận và lọc khung trên máy cục bộ.")


def _transfer(p):
    arm=p.study["arm"]
    p.heading("Thay đổi khi chuyển quy trình huấn luyện",
              f"Cùng dữ liệu Policenta V3   /   Seed 42   ·   V3.1 dùng {arm}   ·   Δ là mức thay đổi tính bằng điểm phần trăm")
    v, t = [], []
    for name,r in zip(MODELS.values(),p.entries):
        for out,before,after in ((v,"base_validation","validation"),(t,"old_test","test")):
            a,b=r[before],r[after]
            g1a,g1b=(m["per_class"][p.classes[0]] for m in (a,b))
            out.append([name,_pct(a["map50_95"]),_pct(b["map50_95"]),_delta(b["map50_95"],a["map50_95"]),
                        _delta(b["f1"],a["f1"]),_delta(b["g1_narrow"]["recall"],a["g1_narrow"]["recall"]),
                        _number(g1b["fp"]-g1a["fp"],0,True),_number(g1b["fn"]-g1a["fn"],0,True)])
    for i,(title,base,new,values) in enumerate((("Validation · Đối chứng E0", "E0", arm, v),
                                              ("Test · So với V3 đã công bố","V3","V3.1",t))):
        y=162+259*i
        p.section(y,title,"Hai cột cuối tính bằng số khung G1")
        p.table(y+22,[152,125,125,124,111,142,151,151],
                ["Mô hình",f"mAP {base}",f"mAP {new}","Δ mAP","Δ F1","Δ Recall hẹp","Δ Báo nhầm","Δ Bỏ sót"],
                values,tint=(3,))
    p.foot("mAP là mAP50–95. Chênh lệch được tính trước khi làm tròn. Ở hai cột lỗi G1, giá trị âm là ít lỗi hơn.",
           "Ngưỡng tối ưu F1 được chọn riêng trên validation. Test lịch sử chỉ dùng để đối chiếu sau khi chốt mô hình.")


def _epochs(p):
    from matplotlib.ticker import FuncFormatter, MaxNLocator
    p.heading("Diễn biến theo từng epoch",
              "Mỗi dòng là một lần train seed 42. Đường chấm dọc đánh dấu epoch được chọn. Mỗi ô có thang dọc riêng.")
    for j,label in enumerate(("Loss train và validation","LR cuối epoch × 1.000","mAP50–95 validation (%)")):
        p.text(337+333*j,159,label,13,INK,"center",True)
    for i,(name,rec) in enumerate(zip(MODELS.values(),p.entries)):
        y=187+124*i
        p.text(LEFT,y+31,name,13,DARK,bold=True)
        p.text(LEFT,y+52,f"Chọn {rec['best_epoch']}/{rec['epochs']}",11,MUTED)
        history=rec["history"]
        epochs=[int(step["epoch"]) for step in history]
        if epochs!=list(range(1,rec["epochs"]+1)) or rec["best_epoch"] not in epochs:
            raise ValueError(f"Incomplete epoch history for {name}")
        for j,keys in enumerate((("train_loss","val_loss"),("lr",),("map50_95",))):
            ax=p.axes(202+333*j,y,270,81)
            ax.set_xlim(.55,epochs[-1]+.45)
            ticks = {1,epochs[-1],*range(10,epochs[-1]-3,10)}
            ax.set_xticks(sorted(ticks))
            ax.axvline(rec["best_epoch"],color=MUTED,linewidth=.9,linestyle=":")
            ax.yaxis.set_major_locator(MaxNLocator(nbins=3,min_n_ticks=2))
            ax.yaxis.set_major_formatter(FuncFormatter(lambda v,_: format(v,".3g").replace(".",",")))
            for k,key in enumerate(keys):
                scale=(1,1000,100)[j]
                vals=[row[key]*scale if row.get(key) is not None else float("nan") for row in history]
                if not any(isfinite(v) for v in vals):
                    continue
                ax.plot(epochs,vals,color=RED if k else TEAL,linestyle="--" if k else "-",
                        marker=".",markersize=3.5,linewidth=1.6)
            if not ax.lines[1:]:
                ax.text(.5,.5,"Không có dữ liệu",ha="center",va="center",color=MUTED,transform=ax.transAxes)
            ax.set_ylim(bottom=0)
    p.foot("Loss train dùng nét liền xanh, loss validation dùng nét đứt cam. YOLO cộng các thành phần loss. Chỉ so diễn biến trong từng mô hình.",
           "Trục ngang là epoch. LR là tốc độ học. mAP ở đây lấy từ nhật ký, có thể khác nhẹ so với điểm sau khi nạp lại checkpoint.")

def _ablation(p):
    screen, runs=p.study["screen"],p.study["ablations"]
    p.heading("Đóng góp của từng thay đổi trên YOLO11n",
              "Validation   /   Seed 42   ·   E0 là mốc. Các lượt đơn chỉ thay một yếu tố. E7 ghép các thay đổi qua vòng sàng lọc.")
    data=[]
    for k in ARMS:
        if k not in runs:
            continue
        r=runs[k]
        m=r["validation"]
        b=r["budget"]
        tag = ARMS[k] if k!="E7" else " + ".join(p.study["combination"]["components"])
        data.append([k,tag,_pct(m["map50_95"]),_delta(m["map50_95"],runs["E0"]["validation"]["map50_95"]),
                     _pct(m["f1"]),_frac(m["per_class"][p.classes[1]]),_frac(b["g1_narrow"]),b["fp"],
                     _number(b["fp_per_image"],3)])
    chosen=screen["candidate"]
    p.section(163,f"Ứng viên kiểm chứng ba seed  ·  {chosen}",
              "Ba cột cuối dùng ngưỡng G1 riêng, tối đa 184 báo nhầm")
    p.table(187,[72,216,137,114,100,102,130,95,117],
            ["Mã","Thay đổi","mAP50–95","Δ mAP","F1","Đúng G2","G1 hẹp","FP G1","FP / ảnh"],
            data,height=40,left=2,focus=(next(i for i,r in enumerate(data) if r[0]==chosen),),tint=(2,))
    qualified=" và ".join(screen["qualified"]) or "Không có"
    p.text(LEFT,630,f"Qua sàng lọc   ·   {qualified}",14,TEAL,bold=True)
    p.foot("Điều kiện sàng lọc là tăng mAP50–95 và giữ hoặc tăng Recall G1 hẹp trong giới hạn báo nhầm. Δ mAP tính bằng điểm phần trăm.",
           "F1 và số G2 đúng dùng ngưỡng chung của từng lượt. G1 hẹp và FP G1 dùng ngưỡng riêng tối ưu Recall G1 trên 179 ảnh.")


def _seeds(p):
    choice=p.study["choice"]
    candidate=choice["candidate"]
    pairs=choice["pairs"]
    p.heading("Độ ổn định khi thay seed",
              f"YOLO11n   /   Validation   ·   Mỗi cặp dùng cùng seed cho E0 và {candidate}. Dấu dương thể hiện {candidate} cao hơn E0.")
    for i,(title,k) in enumerate((("mAP50–95","ap"),("Recall G1 hẹp ở giới hạn 184 báo nhầm","narrow"))):
        y=171+i*248
        p.text(LEFT,y,title,15,DARK,bold=True)
        ref,trial,delta=([row[prefix+k] for row in pairs] for prefix in ("base_","candidate_","delta_"))
        m=max(.5,ceil(100*max(abs(x) for x in delta)*2)/2)
        p.text(RIGHT,y,"Chênh lệch từng cặp, điểm phần trăm",12,MUTED,"right")
        mid=897
        p.rect(mid-.7,y+31,1.4,132,MUTED)
        for j,d in enumerate(delta):
            cy=y+50+44*j
            w=147*abs(100*d)/m
            color=TEAL if d>=0 else RED
            p.rect(mid if d>=0 else mid-w,cy-8,w,16,color)
            p.text(mid+w+9 if d>=0 else mid-w-9,cy,_number(100*d,3,True),12,color,
                   "left" if d>=0 else "right",True)
            p.text(625,cy,f"Seed {pairs[j]['seed']}",11,MUTED)
        rows=[[f"Seed {row['seed']}",_pct(a),_pct(b),_number(100*d,3,True)]
              for row,a,b,d in zip(pairs,ref,trial,delta)]
        rows += [["Trung bình",_pct(mean(ref)),_pct(mean(trial)),_number(100*mean(delta),3,True)],
                 ["Độ lệch chuẩn",*[_number(100*stdev(s),3) for s in (ref,trial,delta)]]]
        for j,cells in enumerate([["Cặp", "E0",candidate,"Δ"], *rows]):
            yy=y+20+31*j
            p.rect(LEFT,yy,546,31,DARK if not j else TINT if j==4 else SHADE if j%2 else WHITE)
            for col,(x,txt) in enumerate(zip((59,320,445,581),cells)):
                p.text(x,yy+15,txt,12,WHITE if not j else INK,"right" if col else "left",j in (0,4))
    p.foot("Độ lệch chuẩn mẫu và Δ tính bằng điểm phần trăm. Hai biểu đồ có thang riêng. Trục đứng đánh dấu chênh lệch bằng 0.",
           "Chỉ ba seed, trong đó seed 42 đã dùng sàng lọc. Một mức tăng trung bình nhỏ chưa đủ chứng minh cải thiện ổn định.")


def _sizes(p):
    bins=("<16","16–<32","32–<64","≥64")
    p.heading("Recall theo kích thước khoảng trống",
              "Validation   /   Cạnh ngắn tính theo pixel sau khi quy cạnh dài ảnh về 640 px. Dùng ngưỡng F1 chung của từng mô hình.")
    for col,txt in enumerate(bins):
        p.text(420+208*col,170,txt+" px",13,DARK,"center",True)
    from matplotlib.colors import LinearSegmentedColormap
    cmap=LinearSegmentedColormap.from_list("recall",[SHADE,"#b1dfd2","#62b7a4"])
    for i,cls in enumerate(p.classes):
        cy=197+157*i
        p.text(LEFT,cy+68,cls,13,INK,bold=True)
        for j,(name,r) in enumerate(zip(MODELS.values(),p.entries)):
            yy=cy+36*j
            p.text(193,yy+17,name,12,MUTED)
            for k,b in enumerate(bins):
                cell=r["sizes"][cls][b]
                x=420+208*k
                v=cell["recall"]
                bg=SHADE if v is None else cmap(v)
                p.rect(x-103,yy,206,34,bg)
                s=NA if v is None else f"{_pct(v)}   ·   {_frac(cell)}"
                p.text(x,yy+17,s,12,INK,"center",True)
    p.foot("Mỗi ô ghi Recall và số khung đúng trên số khung chuẩn. Màu đậm hơn ứng với Recall cao hơn. Dấu — chỉ nhóm không có khung chuẩn.",
           "G1 hẹp gồm hai cột đầu. Các khoảng từ 16, 32 và 64 px tính cả đúng cận dưới. Phân nhóm dùng kích thước nhãn tham chiếu.")


def _errors(p):
    p.heading("Vì sao dự đoán không khớp nhãn?",
              "Validation   /   Ba lớp   ·   Mỗi lỗi được tính đúng một lần ở từng phía. Cùng một cặp có thể gây cả báo nhầm và bỏ sót.")
    parts=(("fp","Báo nhầm",["Trùng","Nhầm lớp","Sai biên","Không ghép"],
            ("duplicate","wrong_class","boundary","unmatched")),
           ("fn","Bỏ sót",["Dưới ngưỡng","Nhầm lớp","Sai biên","Bỏ sót hẳn"],
            ("low_score","wrong_class","boundary","miss")))
    for i,(side,title,labels,keys) in enumerate(parts):
        y=161+254*i
        p.section(y,title+"   ·   "+side.upper(),"Số khung, theo thứ tự ưu tiên từ trái sang phải")
        data=[]
        for name,r in zip(MODELS.values(),p.entries):
            values=[r["errors"][side][k] for k in keys]
            if sum(values)!=r["validation"][side]:
                raise ValueError(f"Error reconciliation failed for {name} {side}")
            data.append([name,*values,sum(values)])
        p.table(y+21,[232,162,162,162,194,145],["Mô hình",*labels,"Tổng"],data,tint=(5,))
    p.foot("Sai biên là dự đoán cùng lớp có IoU từ 0,10 đến dưới 0,50. Dưới ngưỡng là khung ghép đúng nhưng điểm thấp hơn ngưỡng đã chọn.",
           "Không ghép được với nhãn chưa đủ để kết luận đó là nền. Dự án chỉ chấm trong phạm vi các Void gốc đã được phân loại.")


PAGES = {
    "comparison":_comparison, "quality":_quality, "classes":_classes, "g1_errors":_g1_errors,
    "confusion":_confusion, "latency":_latency, "transfer":_transfer, "epochs":_epochs,
    "ablation":_ablation, "seeds":_seeds, "sizes":_sizes, "error_types":_errors,
}


def render(root, dest, study):
    """Export new study artifacts only. Input records must be reconciled by the publisher."""
    if root!=configure():
        raise ValueError("Unexpected project root")
    dest=project_path(root,dest)
    dest.mkdir(parents=True,exist_ok=True)
    paths=[dest/f"baseline_{name}.png" for name in PAGES]
    pdf_path=dest/"baseline_report.pdf"
    for path in [*paths,pdf_path]:
        if path.exists():
            raise FileExistsError(path)
    if set(study["models"])!=set(MODELS) or len(study["class_names"])!=3:
        raise ValueError("Expected four models and three classes")
    from matplotlib import rc_context
    from matplotlib.backends.backend_pdf import PdfPages
    style={"font.family":"DejaVu Sans","mathtext.default":"regular","pdf.fonttype":42,
           "axes.formatter.useoffset":False,"axes.unicode_minus":True}
    with rc_context(style), PdfPages(pdf_path,metadata={"Title":"PS MART Shelf AI · Đối chứng Policenta V3.1"}) as pdf:
        for i,(draw,path) in enumerate(zip(PAGES.values(),paths),1):
            page=_Page(study,i,len(paths))
            draw(page)
            page.fig.savefig(path,format="png",dpi=144)
            pdf.savefig(page.fig)
            page.fig.clear()
