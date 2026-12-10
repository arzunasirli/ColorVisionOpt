"""Publication plots from audited estimates. Infeasible palettes are marked separately."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from PIL import Image

LABEL={"original":"Original","dark":"Dark conversion","okabe_ito":"Okabe–Ito mapping",
       "greedy":"Greedy repair","saved":"Saved ColorVisionOpt"}
COLORS={"original":"#71777d","dark":"#395790","okabe_ito":"#a64634","greedy":"#277659","saved":"#713987"}


def save(fig,path):
    fig.savefig(path,dpi=185,metadata={"CreationDate":None,"ModDate":None})
    plt.close(fig)


def generate(output,rows):
    p=output/"figures"
    p.mkdir(exist_ok=True)
    plt.rcParams.update({"font.family":"DejaVu Sans","font.size":9,"pdf.fonttype":42,
                         "axes.spines.top":False,"axes.spines.right":False})
    names=list(dict.fromkeys(r["interface"] for r in rows))
    fig,axes=plt.subplots(2,3,figsize=(9,5.3),layout="constrained")
    for name,ax in zip(names,axes.flat):
        group=[r for r in rows if r["interface"]==name]
        base=next(r for r in group if r["method"]=="original")["full_modeled_mW_per_pixel"]
        for r in group:
            color=COLORS[r["method"]]
            marker="o" if not r["k"] else ("s" if r["k"]==8 else "^")
            power=100*(r["full_modeled_mW_per_pixel"]/base-1)
            ax.scatter(power,r["primary_worst_delta_e00"],marker=marker,
                       facecolors=color if r["feasible"] else "none",edgecolors=color,s=24,alpha=.83)
        ax.set_title(name.title())
        ax.set_xlabel("Full-render modeled power change (%)")
        ax.set_ylabel("Worst separation (ΔE₀₀)")
        ax.grid(alpha=.2)
    axes.flat[-1].axis("off")
    handles=[Line2D([],[],marker="o",color=COLORS[m],linestyle="none",label=label,markersize=5)
             for m,label in LABEL.items()]
    axes.flat[-1].legend(handles=handles,frameon=False,loc="upper left")
    axes.flat[-1].text(.03,.24,"○ RGB   □ K=8   △ K=16\nOpen marker: infeasible", transform=axes.flat[-1].transAxes)
    fig.suptitle("Practical recoloring and saved solutions · historical PowerTutor model")
    save(fig,p/"power_separation.pdf")
    for name in names:
        fig,axes=plt.subplots(1,5,figsize=(11,2.75),layout="constrained")
        for ax,method in zip(axes,LABEL,strict=True):
            row=next(r for r in rows if r["interface"]==name and r["method"]==method and
                     (not r["k"] if method!="saved" else r["k"]==8 and r["category"]=="balanced"))
            ax.imshow(Image.open(output/row["render_path"]))
            ax.axis("off")
            ax.set_title("Saved balanced, K=8" if method=="saved" else LABEL[method])
        fig.suptitle(name.title()+" · original and recolored viewport")
        save(fig,p/f"{name}_visuals.pdf")
