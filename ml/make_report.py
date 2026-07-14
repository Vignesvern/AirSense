from docx import Document
from docx.shared import Pt, RGBColor, Inches
from docx.enum.text import WD_ALIGN_PARAGRAPH

doc = Document()

# Base font
style = doc.styles['Normal']
style.font.name = 'Calibri'
style.font.size = Pt(11)

def h1(t): doc.add_heading(t, level=1)
def h2(t): doc.add_heading(t, level=2)
def h3(t): doc.add_heading(t, level=3)
def p(t=''): doc.add_paragraph(t)
def b(t): doc.add_paragraph(t, style='List Bullet')
def n(t): doc.add_paragraph(t, style='List Number')

def why(t):
    pp = doc.add_paragraph()
    r = pp.add_run('Why we did this: ')
    r.bold = True
    pp.add_run(t)

def qa(q, a):
    pq = doc.add_paragraph()
    r = pq.add_run('Q: ' + q)
    r.bold = True
    doc.add_paragraph('A: ' + a)
    doc.add_paragraph('')

def table(headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = 'Table Grid'
    hdr = t.rows[0].cells
    for i, hd in enumerate(headers):
        hdr[i].text = hd
        for par in hdr[i].paragraphs:
            for run in par.runs:
                run.bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    doc.add_paragraph('')

# ============ TITLE PAGE ============
title = doc.add_paragraph()
title.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = title.add_run('AirSense: Predictive Air Quality')
r.bold = True
r.font.size = Pt(26)
sub = doc.add_paragraph()
sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
r = sub.add_run('Complete Project Guide and Interview Preparation')
r.font.size = Pt(15)
r.italic = True
meta = doc.add_paragraph()
meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
meta.add_run('Author: Vignesvern Iyer\nProject: AirSense (Indoor Air Quality Monitoring + Predictive ML)\n')
doc.add_paragraph('')
intro = doc.add_paragraph()
intro.add_run(
    'This document explains the AirSense project from top to bottom in plain language: '
    'what it was originally, what we added to make it predictive, and the reason behind '
    'every single decision. The last section is a detailed set of interview questions and '
    'strong answers based on this exact project. You should be able to read this with no prior '
    'machine-learning background and still understand and defend the whole thing.')
doc.add_page_break()

# ============ TABLE OF CONTENTS (manual) ============
h1('What is in this document')
b('Part 1 - The big picture in one page')
b('Part 2 - The original AirSense project (before the upgrade)')
b('Part 3 - Why we decided to add predictive machine learning')
b('Part 4 - The data and how we prepared it')
b('Part 5 - Building and fixing the model (the core ML work)')
b('Part 6 - Shrinking the model for tiny devices (quantization)')
b('Part 7 - Matching the model to the real hardware')
b('Part 8 - Serving the predictions (cloud function + app)')
b('Part 9 - Engineering practices (Git, CI, security)')
b('Part 10 - Final results, all numbers in one place')
b('Part 11 - Honest limitations and future work')
b('Part 12 - Interview questions and strong answers')
b('Part 13 - Glossary of every technical term in simple words')
doc.add_page_break()

# ============ PART 1 ============
h1('Part 1 - The big picture in one page')
p('AirSense is an Internet of Things (IoT) system that measures the air quality inside a room '
  'and shows it on a phone app in real time. A small computer chip (an ESP32) reads sensors for '
  'gas, temperature and humidity, and sends those readings to the cloud (Google Firebase). '
  'A Flutter mobile app reads the cloud and shows the current air quality, with colour-coded '
  'health warnings.')
p('The original system was reactive: it could only tell you that the air is bad right now. '
  'The upgrade we built makes it predictive: it forecasts what the air quality will be in the '
  'near future, so the app can warn you before the air gets bad and you can ventilate in time.')
p('To do this we trained a small machine-learning model on a public air-quality dataset, made '
  'sure it genuinely beats a simple naive guess, shrank it small enough to run on tiny hardware, '
  'and wired it into the existing Firebase + Flutter system through a cloud function. We also '
  'cleaned up some engineering issues (secrets in the code) and added automated testing.')
p('One-line summary for a recruiter: "I turned a reactive IoT air-quality monitor into a '
  'predictive one - I trained a forecasting model that beats the naive baseline by about 26 '
  'percent, quantized it to 35 KB for edge deployment, and served it through a Firebase cloud '
  'function feeding the existing app."')

# ---- architecture diagram ----
import os as _os
_diag = _os.path.expanduser('~/airsense-ml/architecture.png')
if _os.path.exists(_diag):
    h2('Architecture at a glance')
    p('The diagram below shows the full data flow. Blue boxes are the original system; '
      'orange boxes are the predictive machine-learning parts we added.')
    doc.add_picture(_diag, width=Inches(5.6))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER

# ============ PART 2 ============
h1('Part 2 - The original AirSense project (before the upgrade)')
p('This part describes what already existed before we started. Being able to explain the '
  'original system clearly is important - interviewers will ask about the whole thing, not just '
  'the new parts.')

h2('2.1 What it does')
p('AirSense monitors indoor air quality, shows live readings on a mobile app, warns the user '
  'when air quality is poor, and includes user accounts and a simple gamified/reporting element.')

h2('2.2 The hardware')
b('ESP32 microcontroller - a small, cheap, WiFi-enabled chip that runs the firmware and talks to the sensors.')
b('MQ-135 gas sensor (analog pin 34) - a metal-oxide gas sensor that responds to common indoor air pollutants. It outputs one analog value.')
b('DHT11 sensor (pin 27) - measures temperature and humidity.')
b('Flame sensor (pin 32) - detects fire/flame.')
b('LED (pin 12) and buzzer (pin 26) - physical alert outputs.')
why('IoT projects need a microcontroller plus sensors. The ESP32 was chosen because it is '
    'low-cost, has built-in WiFi (needed to reach the cloud), and is extremely common, so there '
    'is a lot of community support. The MQ-135 is the standard hobby air-quality sensor.')

h2('2.3 The firmware (the code on the ESP32)')
p('The firmware runs in a loop roughly every 2 seconds and does the following:')
n('Reads the MQ-135 raw analog value (0 to 4095) and converts it to an air-quality number from 0 to 100.')
n('From that single air-quality number it computes four "gas" values: CO2, CO, methane and ammonia, each by multiplying by a fixed constant (for example CO2 = airQuality x 9.835).')
n('Reads temperature and humidity from the DHT11.')
n('Publishes readings to a public MQTT message broker (broker.emqx.io) on a topic, and also pushes a JSON record to Firebase Realtime Database.')
n('Checks the flame sensor; if a flame is detected it turns on the LED and buzzer.')
n('Listens for remote commands over MQTT to change the alert threshold or turn the alarm on/off.')
p('An important and honest technical detail: the four gases (CO2, CO, methane, ammonia) are not '
  'four independent measurements. They are all the same single MQ-135 reading multiplied by '
  'different constants. So the device really provides one gas signal plus temperature plus humidity.')
why('A single low-cost MQ-135 cannot truly separate individual gases, so the original code '
    'approximated several gas figures from one reading. Knowing this matters a lot later, because '
    'it tells us the real machine-learning input is just gas + temperature + humidity.')

h2('2.4 The cloud (Firebase)')
b('Firebase Realtime Database - stores the sensor readings so the app can read them live.')
b('Firebase Authentication - handles user sign-up and login.')
p('The data is written to a path like UsersData/<userId>/readings/air, and each record looks like: '
  'ammonia, co, humid, methane, ppm (CO2), temp, and time.')
p('The "time" field is the number of seconds since the chip powered on (millis()/1000), not a real '
  'calendar timestamp. This means it resets to zero every time the device reboots.')
why('Firebase was chosen because it gives real-time sync between device and app with very little '
    'backend code, plus ready-made login. It is a popular choice for student and hobby IoT apps.')

h2('2.5 The mobile app (Flutter)')
b('Built with Flutter (the Dart language), so one codebase runs on Android and iOS.')
b('Shows the current CO2 value prominently, with a colour-coded quality label.')
b('Quality bands: Good (under 50), Moderate (51-100), Unhealthy (101-200), Very Unhealthy (201-250), Hazardous (over 250).')
b('Real-time line charts (Syncfusion charts library) with a dropdown to switch between CO2, CO, methane and ammonia.')
p('Honest note on ownership: the Flutter app was largely built by teammates. The project owner '
  '(you) architected the overall system and handled the hardware, firmware, and cloud/data side. '
  'This is exactly why the machine-learning upgrade was designed to live in the parts you own.')

h2('2.6 Honest limitations of the original system')
b('Reactive only - it tells you the air is bad now, but cannot warn you in advance.')
b('No machine learning or intelligence of any kind.')
b('Only the latest reading is stored (the app overwrites a single "air" record), so there is no history to learn from.')
b('The time field is seconds-since-boot, not a real timestamp - unreliable for any time-based analysis.')
b('The four gases are just one sensor reading times constants, not independent measurements.')
b('WiFi password and a Firebase database secret were hardcoded directly in the firmware and committed to a public GitHub repo.')
b('The user ID is hardcoded in the app instead of using the logged-in user.')
why('Listing weaknesses honestly is a strength in interviews. It shows you understand your own '
    'system critically, and it sets up the story of what you improved and what you would do next.')

# ============ PART 3 ============
h1('Part 3 - Why we decided to add predictive machine learning')
p('The goal of the upgrade was to move the product from reactive to proactive: instead of only '
  'saying "air is bad now," forecast the air quality a short time ahead so the app can say '
  '"air will get bad soon - open a window now."')
h2('3.1 Why this specific upgrade')
b('It directly increases the value of the product (prevention beats reaction).')
b('It fits the owner strengths - the model lives in the architecture, data and device layers, not the Flutter app.')
b('It creates a differentiated story. Plenty of people build a sensor-to-app project. Far fewer add real on-device / edge machine learning. That is the niche: edge AI / on-device ML / IoT.')
why('For someone targeting competitive software jobs, a project needs an angle. "Predictive edge '
    'AI on IoT data" is a memorable, in-demand specialty, and it is honest because it builds '
    'directly on a system you already made.')
h2('3.2 The chosen strategy: cloud first, edge later')
p('We decided to first get the model working and served from the cloud (fast to build and test), '
  'and treat running it directly on the ESP32 chip (true edge deployment) as a later stretch goal.')
why('Cloud-first lets you prove the whole idea quickly without fighting microcontroller tooling. '
    'The model is still prepared (quantized) so it can later move to the device. This is a normal, '
    'sensible engineering order: prove value first, optimize placement second.')

# ============ PART 4 ============
h1('Part 4 - The data and how we prepared it')
h2('4.1 Choosing a dataset')
p('We could either collect our own data from the device (which takes weeks) or use a public '
  'dataset. We chose the public UCI Air Quality dataset.')
b('It contains about 9,350 hourly readings over roughly one year from a real monitoring station.')
b('It has metal-oxide gas sensors (the same family as the MQ-135), plus temperature and humidity - the same shape of data AirSense produces.')
b('It also has true pollutant concentrations measured by lab-grade instruments, which we can use as the thing to predict.')
why('Collecting our own data would have blocked all progress for one to two weeks. The UCI set '
    'lets us start immediately, is much larger than we could collect, and crucially mirrors the '
    'AirSense sensor types, so the model we build is relevant to the real device.')

h2('4.2 Cleaning the data')
p('Real datasets are messy. This one had several traps we handled:')
b('It uses semicolons to separate columns and commas as decimal points (European format), so "2,6" means 2.6.')
b('Date and time were in two separate columns in day/month/year and hour.minute.second format; we combined them into a proper timestamp.')
b('Missing values were not blank - they were marked with the special number -200. We converted every -200 into a proper "missing" marker.')
b('There were two empty junk columns at the end of each line, which we dropped.')
why('If you do not handle the -200 trap, your averages and your model become nonsense, because '
    'the computer treats -200 as a real (very negative) reading. Catching this is a classic sign '
    'of someone who actually inspects their data instead of blindly feeding it in.')

h2('4.3 Deciding what to predict (the target)')
p('We measured how much data was missing in each column and found:')
table(['Column', 'Missing', 'Decision'],
      [['NMHC (a gas)', 'about 90 percent', 'Unusable - dropped'],
       ['CO, NOx, NO2 (true gases)', 'about 17-18 percent', 'Too gappy to rely on'],
       ['Metal-oxide sensors, benzene, temp, humidity', 'about 3.9 percent', 'Clean - use these']])
p('We chose to predict benzene concentration (column C6H6). It is clean (only 3.9 percent '
  'missing), it is an actual pollutant level (easy to explain as "air quality"), and it is the '
  'standard target other people use with this dataset.')
why('We let the real missing-data numbers make the decision instead of guessing. Benzene is the '
    'cleanest, most interpretable pollutant available, which makes both the model and the story clear.')

h2('4.4 Feature engineering (the inputs we feed the model)')
p('The model is given a recent window of sensor history plus some extra time features:')
b('The gas sensor readings, temperature and humidity.')
b('The recent history of the target itself (the last value is a very strong clue).')
b('Cyclical time features for hour-of-day and day-of-week, encoded with sine and cosine.')
why('Air quality follows daily rhythms (cooking times, traffic, ventilation). Telling the model '
    'the time of day helps. We use sine and cosine so the model understands that 23:00 and 00:00 '
    'are next to each other, rather than treating hour 23 and hour 0 as far apart.')

h2('4.5 Splitting the data correctly (avoiding leakage)')
p('We split the data into three time-ordered chunks: the earliest 70 percent for training, the '
  'next 15 percent for validation, and the most recent 15 percent for the final test. We did NOT '
  'shuffle the data randomly.')
why('This is one of the most important decisions in the whole project. If you shuffle time-series '
    'data randomly, you accidentally let the model train on future readings and then test on past '
    'ones - this is called data leakage, and it makes your scores look great but the model fails '
    'in the real world. Splitting by time mimics reality: you only ever have the past to predict '
    'the future. Mentioning this in an interview signals real understanding.')

h2('4.6 Scaling the inputs')
p('We standardized the inputs (rescaled them to a common range) using statistics computed only '
  'from the training data, then applied the same transformation to validation and test.')
why('If you compute the scaling using the whole dataset, information about the test period leaks '
    'into training - another subtle form of leakage. Fitting the scaler on training data only '
    'keeps the test set a truly fair, unseen exam.')

h2('4.7 Windowing')
p('We turned the long time-series into many training examples using a sliding window: each '
  'example is the last 24 hours of readings, used to predict the value 1 hour ahead.')
why('24 hours captures a full daily cycle, giving the model enough context. Predicting 1 hour '
    'ahead is a clean, realistic short-term forecast. Windows are also kept inside each split so '
    'a window never crosses from training into test (again, no leakage).')

# ============ PART 5 ============
h1('Part 5 - Building and fixing the model (the core ML work)')
h2('5.1 First, the baselines')
p('Before any model, we measured two naive methods on the test set, in real benzene units:')
table(['Method', 'What it does', 'MAE (lower is better)', 'RMSE'],
      [['Persistence', 'Guess that next hour equals this hour', '2.19', '3.63'],
       ['Moving average', 'Guess the average of the last few hours', '3.14', '4.85']])
p('MAE means Mean Absolute Error - on average how far off the prediction is. The persistence '
  'baseline (just repeat the last value) was the tougher one to beat, at 2.19.')
why('A model is only worth anything if it beats the dumbest reasonable guess. Many people skip '
    'this step and proudly report a number that is actually worse than "just repeat the last '
    'value." Setting a baseline first is honest science and a strong interview talking point.')

h2('5.2 The model: a small 1D convolutional neural network (1D-CNN)')
p('We used a small neural network with two convolution layers that slide over the time axis, '
  'then a couple of standard layers, producing one number (the forecast).')
why('A 1D-CNN is well suited to time-series, is small and fast, trains in seconds on a normal '
    'computer, and importantly compresses well for tiny devices later. We deliberately kept it '
    'small (a few thousand numbers) to avoid overfitting and to keep it edge-friendly.')

h2('5.3 The first attempt failed (and that is a great story)')
p('Our first model used a layer called global average pooling, and it scored an MAE of about '
  '4.05 - worse than the persistence baseline. We did not hide this; we diagnosed it.')
p('The problem: global average pooling averages all 24 hours together, which threw away the most '
  'recent reading - and the most recent reading is exactly the strongest clue (that is why '
  'persistence is so strong). The model literally could not see the value it needed most.')

h2('5.4 The fix: keep recency, and predict the change')
p('We made two changes:')
n('Replaced global average pooling with a Flatten layer, which keeps every time step in order, so the model can still see the most recent hours.')
n('Reframed the task to predict the residual over persistence - that is, predict the CHANGE from the last value rather than the value itself. Then the final forecast is: last value + predicted change.')
why('The residual trick is powerful. It makes the persistence baseline the natural floor: if the '
    'model predicts a change of zero, it exactly equals persistence. So the model can never do '
    'worse than the baseline by much, and it only has to learn the small corrections. This is the '
    'standard professional way to forecast when a strong baseline exists.')
p('Result after the fix: MAE 1.67 and RMSE 2.55 - about 23.7 percent better than persistence. '
  'The model had only about 29,000 parameters (very small).')

# ============ PART 6 ============
h1('Part 6 - Shrinking the model for tiny devices (quantization)')
p('To eventually run on the ESP32 chip, the model must be tiny and use simple arithmetic. We '
  'converted it to TensorFlow Lite and applied int8 quantization, which stores the model using '
  '8-bit whole numbers instead of 32-bit decimals.')
table(['Version', 'Size', 'Note'],
      [['Original Keras model', 'about 372 KB', 'Training format'],
       ['TensorFlow Lite (float32)', 'about 117 KB', 'Standard decimals'],
       ['TensorFlow Lite (int8)', 'about 35.6 KB', '3.3x smaller than float32']])
p('Crucially, accuracy barely changed: the int8 model scored MAE 1.669 versus the full model 1.670 '
  '- essentially zero loss. We used a small set of real training windows to calibrate the '
  'quantization (a representative dataset).')
why('Microcontrollers have very little memory and are much faster with whole-number maths. '
    'Quantization makes the model small and cheap to run on an ESP32. Showing that we shrank it '
    '3.3x with no accuracy loss is exactly the kind of concrete, quantified result that stands '
    'out in an interview.')

# ============ PART 7 ============
h1('Part 7 - Matching the model to the real hardware')
p('When we cloned the actual AirSense repository, we discovered the real device only produces one '
  'gas signal plus temperature plus humidity (remember, the four gases are one sensor times '
  'constants). Our 13-input model could not run on real device data as-is.')
p('So we retrained a model using only gas + temperature + humidity (matching the device exactly), '
  'using the equivalent columns from the UCI data.')
p('Surprising and honest result: the simpler model was actually BETTER - MAE 1.63, about 25.7 '
  'percent better than baseline, beating the 13-input version. The extra gas sensors had mostly '
  'been adding noise.')
why('A model that needs inputs the real device does not have is useless in practice. Matching the '
    'model to the true hardware made the project real and, as a bonus, simpler and more accurate. '
    'The lesson - more inputs are not always better - is a great thing to say in an interview.')
p('We also exported a small configuration file (serving_config.json) holding the exact input order '
  'and scaling numbers, so the serving code reproduces training preprocessing perfectly.')

# ============ PART 8 ============
h1('Part 8 - Serving the predictions (cloud function + app)')
h2('8.1 The Firebase Cloud Function')
p('We wrote a Python cloud function that runs automatically whenever the device writes a new '
  'reading. Each time it:')
n('Appends the reading to a history list with a reliable server-side timestamp.')
n('Keeps only the most recent 24 readings (the window the model needs).')
n('Scales those readings using the exact saved training statistics, runs the int8 model, and reconstructs the forecast as last value + predicted change.')
n('Writes a forecast record (predicted value, and whether it will cross the unhealthy threshold) back to Firebase for the app to read.')
why('A cloud function means the phone app needs no machine-learning code at all - it just reads a '
    'forecast field. It also centralizes the model so we can update it without updating the app. '
    'We had to add a history list because the original system only stored the latest reading, and '
    'forecasting needs a window of recent history.')

h2('8.2 The app change')
p('We added a small banner to the dashboard that reads the forecast field and shows either a '
  'green "air predicted to stay healthy" message or an orange "air predicted to worsen - consider '
  'ventilating" warning.')
why('This is the visible payoff of the whole project: the user now sees a prediction, not just '
    'the current value. We kept the change tiny and self-contained so it did not disturb the rest '
    'of the app (which teammates wrote).')

# ============ PART 9 ============
h1('Part 9 - Engineering practices (Git, CI, security)')
h2('9.1 Version control and pull requests')
p('All changes were made on feature branches and merged through pull requests (PR #1 for the '
  'forecasting feature, PR #2 for the security cleanup), never committed directly to the main '
  'branch.')
why('Working on branches with pull requests is standard professional practice. It keeps the main '
    'branch always working, makes changes reviewable, and looks credible to anyone browsing the repo.')

h2('9.2 Continuous Integration (automated checks)')
p('We added a GitHub Actions workflow that runs the Flutter analyzer automatically on every pull '
  'request. The first run failed - but for an instructive reason: the analyzer flags ANY issue, '
  'and the existing codebase had 283 pre-existing style warnings (but zero real errors). We '
  'changed the check to fail only on real errors, after which it passed, confirming our new code '
  'compiles cleanly.')
why('Automated testing in the cloud let us confirm the app compiles without even installing '
    'Flutter locally. The first failure also taught a real lesson: a style lint is not a compile '
    'error, and a good CI gate should match the question you are actually asking.')

h2('9.3 Security cleanup')
p('The original firmware had the WiFi password and a Firebase database secret hardcoded and '
  'committed to a public repository. We moved these into a secrets.h file that is ignored by Git, '
  'and added a secrets.example.h template with placeholders.')
p('We deliberately did NOT rewrite Git history. The old credential is dead/unused, and rewriting '
  'public history is disruptive and not a guaranteed clean-up once something has been public.')
why('Hardcoded secrets in a public repo are a real security smell and look careless to a recruiter '
    'browsing the code. Moving them out cleans up the current code. We were also honest that '
    'deleting them from the latest commit does not erase them from history - the real fix for a '
    'live secret is to rotate (revoke) it, which the owner can do in the Firebase console.')

# ============ PART 10 ============
h1('Part 10 - Final results, all numbers in one place')
table(['Metric', 'Value'],
      [['Persistence baseline MAE', '2.19'],
       ['Final model MAE (13-input)', '1.67 (about 23.7 percent better)'],
       ['Final model MAE (device-schema, gas+temp+humidity)', '1.63 (about 25.7 percent better)'],
       ['Model parameters', 'about 29,000 (very small)'],
       ['int8 model size', 'about 35 KB'],
       ['Accuracy lost to quantization', 'about 0 percent'],
       ['Training data', 'UCI Air Quality, about 9,350 hourly rows, about 1 year'],
       ['Forecast horizon', '1 hour ahead, using last 24 hours']])

# ============ PART 11 ============
h1('Part 11 - Honest limitations and future work')
b('Cadence mismatch: the firmware sends a reading every ~2 seconds, but the model expects hourly data. Before a live deployment is meaningful, the device should sample hourly, or the model should be retrained at the device rate.')
b('Not yet deployed: the cloud function is written and validated offline but not deployed live, because Firebase Cloud Functions require the paid Blaze plan (which is effectively free at this small scale but needs a billing card).')
b('Trained on a public proxy dataset, not the device own data. The natural next step is to collect real device history and retrain on it.')
b('True edge deployment (running the int8 model directly on the ESP32 with TensorFlow Lite Micro) is prepared but not yet done.')
b('The forecast threshold for "unhealthy" is a configurable placeholder and should be tuned to the device real scale.')
why('Knowing exactly what is unfinished, and why, is a sign of maturity. Each limitation is also '
    'a ready-made answer to the interview question "what would you do next?"')

# ============ PART 12 ============
h1('Part 12 - Interview questions and strong answers')
p('These are grouped by theme. Each answer is written the way you could say it out loud. Adapt '
  'the wording to sound like you.')

h2('12.1 Project overview')
qa('Can you walk me through this project?',
   'AirSense is an IoT system that monitors indoor air quality. An ESP32 reads a gas sensor plus '
   'temperature and humidity, sends them to Firebase, and a Flutter app shows the current air '
   'quality with health warnings. I extended it from reactive to predictive: I trained a small '
   'forecasting model that predicts air quality an hour ahead, made sure it beats a naive '
   'baseline, quantized it to about 35 KB for edge use, and served it through a Firebase cloud '
   'function that the app reads. I also added CI and cleaned up hardcoded secrets.')
qa('What was your specific contribution?',
   'I architected the system and owned the hardware, firmware, cloud/data, and the entire machine-'
   'learning and serving pipeline. The Flutter UI was mostly built by teammates, which is why I '
   'designed the ML upgrade to live in the layers I own - the app only had to read one new field.')

h2('12.2 Data and methodology')
qa('Why did you use a public dataset instead of your own data?',
   'Collecting enough device data would have taken weeks and blocked all progress. The UCI Air '
   'Quality dataset has the same kind of signals as my device - metal-oxide gas sensors plus '
   'temperature and humidity - and is far larger than I could collect quickly. I designed the '
   'pipeline so I can later swap in real device data and retrain.')
qa('How did you split your data, and why does it matter?',
   'I split it chronologically - oldest data for training, newest for testing - and never '
   'shuffled. With time-series, random shuffling leaks future information into training, which '
   'inflates your scores but fails in production. Time-based splitting mirrors reality: you only '
   'have the past to predict the future.')
qa('What is data leakage and where could it have happened here?',
   'Data leakage is when information from the test period sneaks into training, making results '
   'look better than they really are. Two places I guarded against it: I split by time instead of '
   'randomly, and I computed the scaling statistics only on the training data, then applied them '
   'to validation and test.')
qa('Why did you choose benzene as the prediction target?',
   'I checked missing-data rates per column. Benzene was clean (about 4 percent missing), it is '
   'an actual pollutant concentration so it is easy to interpret as air quality, and it is the '
   'common benchmark target for this dataset.')
qa('Why the sine and cosine time features?',
   'Air quality follows daily and weekly rhythms. Encoding hour and day with sine and cosine lets '
   'the model understand that 23:00 and 00:00 are adjacent, instead of treating 23 and 0 as far apart.')

h2('12.3 Modeling')
qa('Why did you start with baselines?',
   'A model is only useful if it beats the simplest reasonable guess. My toughest baseline was '
   'persistence - just repeat the last value - at an MAE of 2.19. Without a baseline you can fool '
   'yourself into shipping a model that is actually worse than doing nothing.')
qa('Why a 1D-CNN rather than an LSTM or a Transformer?',
   'For a short window and a small dataset, a 1D-CNN is fast, small, and less prone to overfitting, '
   'and it quantizes cleanly for edge devices. LSTMs and Transformers are heavier and were not '
   'needed for a 24-hour window predicting one hour ahead. I valued simplicity and edge-friendliness.')
qa('Tell me about a bug or failure in this project.',
   'My first model actually lost to the naive baseline - MAE 4.05 versus 2.19. I diagnosed it: I '
   'was using global average pooling, which averaged all 24 hours and discarded the most recent '
   'reading - the single strongest predictor. I fixed it two ways: I switched to a Flatten layer '
   'so the model keeps recency, and I reframed the problem to predict the change from the last '
   'value instead of the value itself. That made the baseline the floor and got me to MAE 1.67, '
   'about 24 percent better. The failure-and-fix is honestly the part I am most proud of.')
qa('What does "predict the residual over persistence" mean and why do it?',
   'Instead of predicting tomorrow value directly, I predict the difference between the next value '
   'and the last observed value, then add it back. This guarantees that if the model predicts '
   'zero change, it matches the persistence baseline exactly, so the baseline becomes a floor and '
   'the model only learns the small corrections. It is the standard approach when a strong naive '
   'baseline exists.')
qa('How did you measure success?',
   'Mean Absolute Error and Root Mean Squared Error on a held-out test set in real units, always '
   'compared against the baselines. MAE tells you the typical error size; RMSE punishes large '
   'errors more.')

h2('12.4 Edge / quantization')
qa('What is quantization and why use it?',
   'Quantization stores the model using 8-bit whole numbers instead of 32-bit decimals. It makes '
   'the model much smaller and faster, which matters on a microcontroller with little memory. I '
   'shrank mine about 3.3x to 35 KB with essentially no accuracy loss, using a small representative '
   'sample of training data to calibrate it.')
qa('Why keep the model so small?',
   'It has to eventually run on an ESP32, which has very limited memory and compute. A small model '
   'also trains faster and overfits less on a modest dataset. I deliberately used only about 29,000 '
   'parameters.')

h2('12.5 Systems and architecture')
qa('Why serve the model from the cloud instead of on the device first?',
   'Cloud-first let me prove the whole idea quickly without fighting microcontroller tooling, and '
   'it means the phone needs no ML code - it just reads a forecast field. I still quantized the '
   'model so it can move to the device later. Prove value first, optimize placement second.')
qa('How does the cloud function actually work?',
   'It triggers whenever the device writes a new reading. It appends that reading to a history '
   'list with a server timestamp, keeps the last 24, scales them with the exact saved training '
   'statistics, runs the int8 model, reconstructs the forecast as last value plus predicted '
   'change, and writes the result back to Firebase for the app.')
qa('You found the device only had one real gas signal. What did you do?',
   'I retrained the model on exactly what the device produces - gas, temperature and humidity. '
   'Interestingly the simpler model was actually better, because the extra gas channels were '
   'mostly noise. It taught me that matching the model to the real input is more important than '
   'adding more features.')

h2('12.6 Engineering practices')
qa('How did you ensure code quality?',
   'I used feature branches and pull requests, never committing to main directly, and added a '
   'GitHub Actions CI check that runs the Flutter analyzer on every PR. That let me confirm the '
   'app compiles in the cloud without installing Flutter locally.')
qa('Your CI failed at first. What happened?',
   'The analyzer fails on any issue, and the legacy codebase had 283 pre-existing style warnings '
   'but zero real errors. I changed the gate to fail only on real errors, which is the question I '
   'actually cared about - does it compile - and then it passed.')
qa('You found secrets in the repo. How did you handle it?',
   'I moved the WiFi password and Firebase secret out of the source into a gitignored secrets file '
   'with a committed template. I was also clear that deleting them from the latest commit does not '
   'remove them from history - for a live secret the real fix is to rotate it in the console. In '
   'this case the credential was already dead, so I did not rewrite history.')

h2('12.7 Reflection')
qa('What would you do differently or next?',
   'Three things: fix the sampling cadence so the device data matches the model timeframe; collect '
   'real device history and retrain on it instead of the public proxy; and complete true edge '
   'deployment by running the int8 model directly on the ESP32 with TensorFlow Lite Micro. I would '
   'also deploy the cloud function live once the cadence is fixed.')
qa('What was the hardest part?',
   'Diagnosing why my first model lost to the baseline. It forced me to really understand what the '
   'model could and could not see, which led to the recency fix and the residual framing.')
qa('What did you learn?',
   'That a strong baseline is essential, that matching the model to the real hardware beats adding '
   'features, that small models with the right framing can beat bigger ones, and that honest '
   'evaluation - no leakage, real held-out test - is what makes results trustworthy.')

# ============ PART 13 ============
h1('Part 13 - Glossary of every technical term in simple words')
def gloss(term, meaning):
    pp = doc.add_paragraph()
    r = pp.add_run(term + ': ')
    r.bold = True
    pp.add_run(meaning)
gloss('IoT (Internet of Things)', 'Everyday physical devices with sensors that connect to the internet.')
gloss('ESP32', 'A small, cheap microcontroller chip with built-in WiFi that runs the device code.')
gloss('Microcontroller', 'A tiny computer on a single chip, used to control hardware like sensors.')
gloss('MQ-135', 'A low-cost metal-oxide gas sensor that responds to common air pollutants.')
gloss('DHT11', 'A small sensor that measures temperature and humidity.')
gloss('Firmware', 'The program that runs directly on the hardware chip.')
gloss('MQTT', 'A lightweight messaging system commonly used to send IoT sensor data.')
gloss('Firebase', 'Google cloud platform that here stores data and handles user login in real time.')
gloss('Realtime Database', 'A Firebase database that instantly syncs data between device and app.')
gloss('Flutter', 'A toolkit (using the Dart language) for building one app that runs on Android and iOS.')
gloss('Machine learning model', 'A program that learns patterns from data to make predictions.')
gloss('Time-series', 'Data recorded over time, in order (like hourly sensor readings).')
gloss('Forecasting', 'Predicting future values of a time-series.')
gloss('Feature', 'An input given to the model (for example temperature, or hour of day).')
gloss('Target', 'The thing the model is trying to predict (here, benzene level).')
gloss('Baseline', 'A simple reference method your model must beat to be worthwhile.')
gloss('Persistence baseline', 'The naive guess that the next value equals the last value.')
gloss('Data leakage', 'Accidentally letting future or test information into training, faking good results.')
gloss('Training / validation / test sets', 'Data for learning, for tuning, and for the final fair exam.')
gloss('Scaling (standardization)', 'Rescaling inputs to a common range so the model trains better.')
gloss('Window', 'A fixed-length slice of recent history fed to the model (here, 24 hours).')
gloss('Horizon', 'How far into the future you predict (here, 1 hour).')
gloss('1D-CNN', 'A small neural network that slides filters along the time axis - good for time-series.')
gloss('Overfitting', 'When a model memorizes the training data and fails on new data.')
gloss('Residual', 'The difference between two values; here, the change from the last reading.')
gloss('MAE (Mean Absolute Error)', 'The average size of the prediction error. Lower is better.')
gloss('RMSE (Root Mean Squared Error)', 'Like MAE but punishes large errors more. Lower is better.')
gloss('Parameters', 'The internal numbers a model learns. Fewer means a smaller, simpler model.')
gloss('Quantization', 'Storing a model with 8-bit whole numbers to make it smaller and faster.')
gloss('int8', 'An 8-bit whole number format used in quantized models.')
gloss('TensorFlow Lite / TFLite Micro', 'Tools to run models on phones and on tiny microcontrollers.')
gloss('Cloud function', 'Small code that runs in the cloud automatically in response to an event.')
gloss('CI (Continuous Integration)', 'Automated checks (like compiling) that run on every code change.')
gloss('Pull request (PR)', 'A proposed set of changes, reviewed before merging into the main code.')
gloss('Quantization calibration / representative dataset', 'A few real samples used to set the number ranges during quantization.')

import os
out = os.path.expanduser('~/AirSense-Project-Complete-Guide.docx')
doc.save(out)
print('SAVED:', out)
print('paragraphs:', len(doc.paragraphs))
