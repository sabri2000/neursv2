# dashboard/charts.py
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import io
import base64
from decimal import Decimal

COLORS = ['#3b82f6', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6',
          '#06b6d4', '#f97316', '#84cc16', '#ec4899', '#6366f1']

def fig_to_b64(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=110, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    buf.seek(0)
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode()

def make_line_chart(labels, values, title, color='#3b82f6'):
    # Convertir les valeurs Decimal en float
    values = [float(v) if isinstance(v, Decimal) else v for v in values]
    
    fig, ax = plt.subplots(figsize=(13, 6.5))
    fig.patch.set_facecolor('#f8fafc')
    ax.set_facecolor('#f8fafc')
    ax.plot(labels, values, marker='o', color=color, linewidth=2.5,
            markersize=7, markerfacecolor='white', markeredgewidth=2.5)
    ax.fill_between(range(len(labels)), values,
                    alpha=0.12, color=color)
    ax.set_title(title, fontsize=14, fontweight='bold', pad=14, color='#1e293b')
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=40, ha='right', fontsize=8, color='#64748b')
    ax.tick_params(axis='y', labelcolor='#64748b', labelsize=9)
    ax.grid(True, alpha=0.25, linestyle='--', color='#94a3b8')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#e2e8f0')
    ax.spines['bottom'].set_color('#e2e8f0')
    plt.tight_layout()
    return fig_to_b64(fig)

def make_pie_chart(labels, values, title):
    # Convertir les valeurs Decimal en float
    values = [float(v) if isinstance(v, Decimal) else v for v in values]
    
    if not any(values):
        return ''
    fig, ax = plt.subplots(figsize=(7, 5.5))
    fig.patch.set_facecolor('#f8fafc')
    ax.set_facecolor('#f8fafc')
    wedges, texts, autotexts = ax.pie(
        values, labels=labels, autopct='%1.1f%%',
        colors=COLORS[:len(labels)], startangle=90,
        wedgeprops=dict(edgecolor='white', linewidth=2),
        pctdistance=0.82
    )
    for t in texts:
        t.set_color('#334155')
        t.set_fontsize(9)
    for at in autotexts:
        at.set_color('white')
        at.set_fontweight('bold')
        at.set_fontsize(8.5)
    ax.set_title(title, fontsize=13, fontweight='bold', pad=14, color='#1e293b')
    plt.tight_layout()
    return fig_to_b64(fig)

def make_bar_chart(labels, values, title, color='#3b82f6', horizontal=False):
    # Convertir les valeurs Decimal en float
    values = [float(v) if isinstance(v, Decimal) else v for v in values]
    
    fig, ax = plt.subplots(figsize=(11, 4.5))
    fig.patch.set_facecolor('#f8fafc')
    ax.set_facecolor('#f8fafc')
    bar_colors = COLORS[:len(labels)] if len(set([color])) < 2 else [color]*len(labels)
    
    if horizontal:
        bars = ax.barh(labels, values, color=bar_colors, edgecolor='white',
                       linewidth=1.5, height=0.6)
        for bar, val in zip(bars, values):
            ax.text(bar.get_width() + max(values)*0.01, bar.get_y() + bar.get_height()/2,
                    str(val), va='center', ha='left', fontsize=9, color='#334155')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.tick_params(axis='x', labelcolor='#64748b', labelsize=9)
        ax.tick_params(axis='y', labelcolor='#334155', labelsize=9)
        ax.grid(True, alpha=0.2, linestyle='--', axis='x', color='#94a3b8')
    else:
        bars = ax.bar(labels, values, color=bar_colors, edgecolor='white',
                      linewidth=1.5, width=0.6)
        for bar, val in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height() + max(values)*0.01,
                    str(val), ha='center', va='bottom', fontsize=9, color='#334155')
        ax.spines['top'].set_visible(False)
        ax.spines['right'].set_visible(False)
        ax.tick_params(axis='x', labelcolor='#334155', labelsize=9)
        ax.tick_params(axis='y', labelcolor='#64748b', labelsize=9)
        ax.grid(True, alpha=0.2, linestyle='--', axis='y', color='#94a3b8')
        plt.xticks(rotation=30, ha='right')
    
    ax.spines['left'].set_color('#e2e8f0')
    ax.spines['bottom'].set_color('#e2e8f0')
    ax.set_title(title, fontsize=13, fontweight='bold', pad=14, color='#1e293b')
    plt.tight_layout()
    return fig_to_b64(fig)

def make_grouped_bar(labels, datasets, title):
    """Multi-series bar chart."""
    import numpy as np
    
    # Convertir toutes les valeurs Decimal en float
    datasets_converted = []
    for ds_label, ds_values, ds_color in datasets:
        ds_values = [float(v) if isinstance(v, Decimal) else v for v in ds_values]
        datasets_converted.append((ds_label, ds_values, ds_color))
    
    fig, ax = plt.subplots(figsize=(11, 4.5))
    fig.patch.set_facecolor('#f8fafc')
    ax.set_facecolor('#f8fafc')
    x = np.arange(len(labels))
    n = len(datasets_converted)
    width = 0.7 / n
    for i, (ds_label, ds_values, ds_color) in enumerate(datasets_converted):
        offset = (i - n/2 + 0.5) * width
        bars = ax.bar(x + offset, ds_values, width, label=ds_label,
                      color=ds_color, edgecolor='white', linewidth=1.2)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=30, ha='right', fontsize=9, color='#334155')
    ax.tick_params(axis='y', labelcolor='#64748b', labelsize=9)
    ax.legend(fontsize=9)
    ax.set_title(title, fontsize=13, fontweight='bold', pad=14, color='#1e293b')
    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color('#e2e8f0')
    ax.spines['bottom'].set_color('#e2e8f0')
    ax.grid(True, alpha=0.2, linestyle='--', axis='y', color='#94a3b8')
    plt.tight_layout()
    return fig_to_b64(fig)