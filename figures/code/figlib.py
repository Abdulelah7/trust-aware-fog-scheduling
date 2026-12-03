"""Shared drawing helpers for the four diagrams (Figs. 1-4)."""
import glob
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

for f in glob.glob('/usr/share/texmf/fonts/opentype/public/tex-gyre/texgyretermes-*.otf'):
    font_manager.fontManager.addfont(f)
plt.rcParams.update({'font.family': 'TeX Gyre Termes', 'font.size': 7, 'mathtext.fontset': 'stix'})

INK = '#1f1f1f'; SUB = '#3a3a3a'; EDGE = '#5f6b7a'; BOX = '#ffffff'; FLOW = '#2a4d7a'
COLS = {'iot': '#eaf2fb', 'fog': '#fdf1e7', 'chain': '#e8f6f1', 'trust': '#f3eefa', 'eval': '#f2f2f2'}


def canvas(w_in, h_in, w, h):
    fig, ax = plt.subplots(figsize=(w_in, h_in))
    ax.set_xlim(0, w); ax.set_ylim(0, h); ax.axis('off')
    fig.subplots_adjust(0, 0, 1, 1)
    return fig, ax


def panel(ax, x, y, w, h, title, col, sub=None, fs=8.0, title_dy=2.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.2,rounding_size=1.2', fc=col, ec=EDGE, lw=0.8))
    ax.text(x + w / 2, y + h - title_dy, title, ha='center', va='center', fontsize=fs, weight='bold', color=INK)
    if sub:
        ax.text(x + w / 2, y + h - title_dy - 2.6, sub, ha='center', va='center', fontsize=fs - 1.8, style='italic', color=SUB)


def box(ax, x, y, w, h, title=None, lines=(), fs=6.6, tfs=None, center=False, lw=0.6, ls=1.22):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.15,rounding_size=0.8', fc=BOX, ec=EDGE, lw=lw))
    tfs = tfs or fs + 0.6
    if center:
        txt = '\n'.join(([title] if title else []) + list(lines))
        ax.text(x + w / 2, y + h / 2, txt, ha='center', va='center', fontsize=fs, color=INK, linespacing=ls)
        return
    ty = y + h - 1.2
    if title:
        ax.text(x + 0.9, ty, title, ha='left', va='top', fontsize=tfs, weight='bold', color=INK)
        ty -= 2.7
    if lines:
        ax.text(x + 0.9, ty, '\n'.join(lines), ha='left', va='top', fontsize=fs, color=SUB, linespacing=ls)


def arrow(ax, x1, y1, x2, y2, label=None, lx=None, ly=None, fs=6.2, ha='center', va='center', rad=0.0, lw=0.9):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle='-|>', mutation_scale=8, lw=lw, color=FLOW,
                                 connectionstyle=f'arc3,rad={rad}', shrinkA=0, shrinkB=0))
    if label:
        ax.text((x1 + x2) / 2 if lx is None else lx, (y1 + y2) / 2 if ly is None else ly, label,
                ha=ha, va=va, fontsize=fs, color=FLOW, linespacing=1.1)


def save(fig, name, dpi=600):
    import os
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
    fig.savefig(os.path.join(out, name), dpi=dpi)
    plt.close(fig)
