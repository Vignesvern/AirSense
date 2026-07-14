from docx import Document
from docx.shared import Pt, Inches, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
import os

doc = Document()
# tighter margins for one-pager feel
for s in doc.sections:
    s.top_margin = Inches(0.6); s.bottom_margin = Inches(0.6)
    s.left_margin = Inches(0.7); s.right_margin = Inches(0.7)
doc.styles['Normal'].font.name = 'Calibri'
doc.styles['Normal'].font.size = Pt(10)

def heading(t, size=14):
    pp = doc.add_paragraph(); r = pp.add_run(t); r.bold = True; r.font.size = Pt(size)
    r.font.color.rgb = RGBColor(0x1f, 0x3a, 0x5f)
def bullet(t):
    doc.add_paragraph(t, style='List Bullet')

title = doc.add_paragraph(); title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run('AirSense - Interview Cheat-Sheet'); r.bold = True; r.font.size = Pt(18)
sub = doc.add_paragraph(); sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = sub.add_run('Predictive air quality on IoT - one-page quick review'); r.italic = True

heading('The 60-second pitch')
doc.add_paragraph(
    'AirSense is an IoT air-quality monitor: an ESP32 reads a gas sensor plus temperature and '
    'humidity and sends them to Firebase, and a Flutter app shows the live air quality. I made it '
    'predictive - I trained a small model that forecasts air quality an hour ahead, confirmed it '
    'beats the naive baseline by about 26 percent, quantized it to 35 KB for edge deployment, and '
    'served it through a Firebase cloud function that the app reads. I also added CI and removed '
    'hardcoded secrets.')

heading('Key numbers (memorize these)')
t = doc.add_table(rows=1, cols=2); t.style = 'Table Grid'
t.rows[0].cells[0].text = 'Metric'; t.rows[0].cells[1].text = 'Value'
for k, v in [
    ('Persistence baseline MAE', '2.19'),
    ('Final model MAE', '1.63  (about 26% better than baseline)'),
    ('Model size (int8)', 'about 35 KB, ~0% accuracy loss'),
    ('Model parameters', 'about 29,000 (very small)'),
    ('Data', 'UCI Air Quality, ~9,350 hourly rows, ~1 year'),
    ('Forecast', '1 hour ahead from last 24 hours'),
]:
    c = t.add_row().cells; c[0].text = k; c[1].text = v

heading('Decisions and the one-line "why"')
bullet('Public UCI dataset -> mirrors my sensors (gas+temp+humidity), start now instead of waiting weeks.')
bullet('Predict benzene -> cleanest, interpretable pollutant in the data.')
bullet('Split by time, not randomly -> avoids data leakage (future leaking into training).')
bullet('Scale using training stats only -> keep the test set a fair, unseen exam.')
bullet('Baselines first -> a model must beat "just repeat the last value" to be worth anything.')
bullet('1D-CNN, kept small -> fast, low overfitting, quantizes well for the edge.')
bullet('Predict the change (residual) over persistence -> baseline becomes the floor; model learns only corrections.')
bullet('int8 quantization -> 3.3x smaller for the ESP32 with no real accuracy loss.')
bullet('Match model to real device (gas+temp+humidity) -> simpler model was actually better; extra sensors were noise.')
bullet('Cloud function serving -> phone needs no ML code; update model without updating app.')

heading('If they ask... say...')
def qa(q, a):
    pp = doc.add_paragraph(); r = pp.add_run(q + '  '); r.bold = True; pp.add_run(a)
qa('Biggest challenge?', 'My first model lost to the baseline. I found global pooling discarded the most recent reading, switched to Flatten, and predicted the residual over persistence - got to 26% better.')
qa('Data leakage?', 'Guarded it twice: time-based split, and scaling fit on training data only.')
qa('Why a CNN?', 'Small dataset and short window - a 1D-CNN is fast, robust, and edge-friendly vs heavier LSTM/Transformer.')
qa('What is quantization?', 'Storing the model as 8-bit integers - smaller and faster for microcontrollers; I lost ~0 accuracy.')
qa('What next?', 'Fix sampling cadence, collect real device data and retrain, deploy live, and run on the ESP32 with TFLite Micro.')

_diag = os.path.expanduser('~/airsense-ml/architecture.png')
if os.path.exists(_diag):
    doc.add_page_break()
    heading('Architecture')
    doc.add_picture(_diag, width=Inches(4.8))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

out = os.path.expanduser('~/AirSense-Interview-CheatSheet.docx')
doc.save(out)
print('SAVED:', out)
