"""
ela_tool.py — Ferramenta de Error Level Analysis.

Reusa simple_ela() do forense.py, adicionando interpretação 
dos resultados em um AgentReport estruturado.
"""
import base64
import io
import numpy as np
from PIL import Image, ImageChops

from app.schemas.agent_reports import AgentReport


def run_ela_analysis(img: Image.Image) -> AgentReport:
    """
    Executa ELA na imagem e retorna relatório estruturado.
    
    Lógica: Comprime em JPEG q95 → compara com original → 
    diferenças altas = manipulação ou geração por IA.
    """
    try:
        img_rgb = img.convert('RGB')
        
        # Compressão e diferença
        temp_io = io.BytesIO()
        img_rgb.save(temp_io, format='JPEG', quality=95)
        temp_io.seek(0)
        img_compressed = Image.open(temp_io)
        
        diff = ImageChops.difference(img_rgb, img_compressed)
        diff_array = np.array(diff)
        ela_score = float(np.mean(diff_array))
        
        # Percentuais para análise granular
        diff_gray = np.mean(diff_array, axis=2)
        pct_high = float(np.mean(diff_gray > 10) * 100)  # % pixels com diferença alta
        max_diff = float(np.max(diff_gray))
        
        # Heatmap vermelho
        p99 = np.percentile(diff_gray, 99.5)
        scale = 255.0 / p99 if p99 > 0 else 1
        diff_scaled = diff.point(lambda i: min(255, i * scale)).convert('L')
        zero = Image.new('L', diff_scaled.size, 0)
        diff_heatmap = Image.merge('RGB', (diff_scaled, zero, zero))
        
        ela_io = io.BytesIO()
        diff_heatmap.save(ela_io, format='JPEG', quality=85)
        ela_base64 = base64.b64encode(ela_io.getvalue()).decode('utf-8')
        
        # Interpretação
        if ela_score > 0.80:
            score = min(1.0, ela_score / 1.5)
            confidence = 85
            explanation = (
                f"A análise ELA revelou anomalias significativas de compressão (score={ela_score:.2f}). "
                f"{pct_high:.1f}% dos pixels apresentam diferenças acima do limiar. "
                f"Isso indica fortemente manipulação digital ou geração por IA, "
                f"pois imagens reais tendem a ter compressão uniforme."
            )
        elif ela_score > 0.50:
            score = ela_score / 2.0
            confidence = 60
            explanation = (
                f"A análise ELA encontrou algumas variações de compressão (score={ela_score:.2f}). "
                f"Isso pode indicar edição parcial, recompressão de rede social, "
                f"ou características borderline de geração por IA. "
                f"A imagem requer análise cruzada com outras métricas."
            )
        else:
            score = ela_score / 3.0
            confidence = 80
            explanation = (
                f"A análise ELA mostra compressão uniforme e orgânica (score={ela_score:.2f}). "
                f"Apenas {pct_high:.1f}% dos pixels têm diferenças significativas. "
                f"Isso é típico de fotografias reais não editadas."
            )
        
        return AgentReport(
            agent_name="ELA Specialist",
            score=round(min(1.0, max(0.0, score)), 4),
            confidence=confidence,
            explanation=explanation,
            evidence=f"data:image/jpeg;base64,{ela_base64}" if ela_base64 else None,
            raw_metrics={
                "ela_score": round(ela_score, 4),
                "pct_high_diff": round(pct_high, 2),
                "max_diff": round(max_diff, 2),
            },
        )
        
    except Exception as e:
        return AgentReport(
            agent_name="ELA Specialist",
            score=0.5,
            confidence=0,
            explanation=f"Erro na análise ELA: {e}",
            raw_metrics={"error": str(e)},
        )
