"""
pdf_service.py — Gerador de Laudos Forenses Profissionais em PDF.
Usa fpdf2 para criar documentos timbrados com gráficos, textos e evidências.
"""
import base64
import io
from datetime import datetime
from fpdf import FPDF
from PIL import Image

class ForensicReportPDF(FPDF):
    def header(self):
        # Logo placeholder (podemos adicionar um logo .png real depois)
        self.set_font("helvetica", "B", 20)
        self.set_text_color(139, 92, 246) # Cor violeta do sistema
        self.cell(0, 10, "EXPLORAI FORENCE", ln=True, align="C")
        self.set_font("helvetica", "I", 10)
        self.set_text_color(100, 116, 139) # Muted text
        self.cell(0, 10, "Laudo Técnico de Autenticidade Digital", ln=True, align="C")
        self.ln(10)

    def footer(self):
        self.set_y(-15)
        self.set_font("helvetica", "I", 8)
        self.set_text_color(148, 163, 184)
        self.cell(0, 10, f"Página {self.page_no()} | ExplorAI Forence - Inteligência Artificial a serviço da verdade.", align="C")

    def chapter_title(self, title):
        self.set_font("helvetica", "B", 14)
        self.set_fill_color(248, 250, 252)
        self.set_text_color(30, 41, 59)
        self.cell(0, 10, f"  {title}", ln=True, fill=True)
        self.ln(4)

    def chapter_body(self, body):
        self.set_font("helvetica", "", 11)
        self.set_text_color(71, 85, 105)
        # Filtra caracteres incompatíveis com a fonte padrão (ex: emojis)
        safe_body = body.encode('latin-1', 'replace').decode('latin-1')
        self.multi_cell(0, 6, safe_body)
        self.ln()

def generate_forensic_pdf(data: dict) -> bytes:
    """
    Gera o PDF em memória a partir dos dados da análise.
    Data é o dicionário 'result_json' salvo no PocketBase.
    """
    pdf = ForensicReportPDF()
    pdf.add_page()
    
    # --- CAPA / RESUMO ---
    pdf.set_font("helvetica", "B", 12)
    pdf.cell(0, 10, f"ID da Análise: {data.get('analysis_id', 'N/A')}", ln=True)
    pdf.cell(0, 10, f"Data do Processamento: {datetime.now().strftime('%d/%m/%Y %H:%M')}", ln=True)
    pdf.ln(5)
    
    # Badge de Veredito
    classification = data.get("classification", "Incerto")
    prob = data.get("ia_probability_percent", 0.0)
    pdf.set_font("helvetica", "B", 16)
    if classification == "Provável IA":
        pdf.set_text_color(239, 68, 68) # Red
    elif classification == "Provável real":
        pdf.set_text_color(34, 197, 94) # Green
    else:
        pdf.set_text_color(245, 158, 11) # Orange
        
    pdf.cell(0, 15, f"VEREDITO: {classification.upper()} ({prob}%)", ln=True, align="C")
    pdf.set_text_color(0, 0, 0)
    pdf.ln(10)
    
    # --- SEÇÃO 1: PARECER DO SUPERVISOR ---
    pdf.chapter_title("1. Parecer Consolidado do Supervisor IA")
    explanation = data.get("supervisor_explanation", "Nenhuma explicação detalhada disponível.")
    pdf.chapter_body(explanation)
    
    # --- SEÇÃO 2: ANÁLISE DOS ESPECIALISTAS ---
    pdf.chapter_title("2. Detalhamento Técnico dos Agentes")
    
    agents = data.get("agent_reports", [])
    if not agents:
        pdf.chapter_body("Não houve relatórios individuais de agentes para esta análise.")
    else:
        for agent in agents:
            name = agent.get("agent_name", "Agente Desconhecido")
            score = agent.get("score", 0.0)
            conf = agent.get("confidence", 0)
            expl = agent.get("explanation", "")
            
            pdf.set_font("helvetica", "B", 11)
            pdf.cell(0, 10, f"- {name} (Confiança: {conf}%)", ln=True)
            pdf.set_font("helvetica", "", 10)
            pdf.chapter_body(expl)
            
    # --- SEÇÃO 3: EVIDÊNCIA VISUAL (ELA HEATMAP) ---
    heatmap_b64 = data.get("ela_heatmap_full")
    if heatmap_b64 and "base64," in heatmap_b64:
        try:
            pdf.add_page()
            pdf.chapter_title("3. Evidência Visual: Error Level Analysis (ELA)")
            
            # Decodificar base64 para imagem PIL
            header, encoded = heatmap_b64.split(",", 1)
            image_data = base64.b64decode(encoded)
            img = Image.open(io.BytesIO(image_data))
            
            # Converter para RGB se necessário (FPS2 gosta de RGB/PNG)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            
            # Salvar temporariamente na memória para o FPDF
            img_byte_arr = io.BytesIO()
            img.save(img_byte_arr, format='PNG')
            img_byte_arr.seek(0)
            
            # Adicionar ao PDF (centralizado)
            # FPDF2 pode aceitar BytesIO diretamente
            pdf.image(img_byte_arr, x=30, w=150)
            pdf.ln(10)
            pdf.chapter_body("O mapa de calor acima mostra as regiões onde a compressão JPEG é inconsistente. Cores quentes indicam áreas com alta probabilidade de edição digital ou síntese artificial.")
        except Exception as e:
            pdf.chapter_body(f"Erro ao renderizar evidência visual: {str(e)}")

    # Retornar bytes do PDF
    return pdf.output()
