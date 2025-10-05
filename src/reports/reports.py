import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import pandas as pd


def save_performance_pdf(equity: pd.Series, trades: pd.DataFrame, path: str):
    with PdfPages(path) as pdf:
        # Equity
        fig, ax = plt.subplots(figsize=(8, 4))
        if equity is not None and not equity.empty:
            try:
                equity.plot(ax=ax, title="Equity Curve")
            except Exception:
                ax.plot(range(len(equity)), equity.values)
        else:
            ax.text(0.5, 0.5, 'No equity data', ha='center')
        ax.set_xlabel("Index")
        ax.set_ylabel("Equity")
        pdf.savefig(fig)
        plt.close(fig)

        # trades summary
        fig2, ax2 = plt.subplots(figsize=(8, 4))
        if trades is not None and not trades.empty:
            try:
                ax2.table(cellText=trades.head(20).values, colLabels=trades.columns, loc='center')
                ax2.axis('off')
            except Exception:
                ax2.text(0.5, 0.5, 'Trades present (unable to render table)', ha='center')
        else:
            ax2.text(0.5, 0.5, 'No trades', ha='center')
        pdf.savefig(fig2)
        plt.close(fig2)
