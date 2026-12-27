"""Every name, definition and threshold for construction stages. The numbers are provisional: change them only by using the 20 building projects."""
import hashlib

# The four names agreed in TEAM-WORK-GUIDE.md. page.js repeats these words and a test checks that they match.
STAGES = {
    'cleared ground': 'open ground, no structure visible',
    'structure rising': 'foundations or an unfinished building visible',
    'visually complete': 'finished roof and outside, no visible work',
    'unsure': 'blurred, hidden or between stages',
}
VISIBLE = [s for s in STAGES if s != 'unsure']   # the model learns these three. "unsure" is an answer it can give, not a look it can learn
WORK_QUESTION = 'Any sign of work?'   # asked only for cleared ground, and kept only in the label files
WORK_ANSWERS = ['yes', 'no', "can't tell"]

# Changes by itself when a stage name or definition changes, so older labels are asked for again.
DEFINITIONS = hashlib.sha256(repr(sorted(STAGES.items())).encode()).hexdigest()[:8]

FIRST_PHOTO = '2019-01-01'   # radar starts in February 2017, so earlier photos have too little radar before them

# Signals
RECENT_SCENES = 3            # the middle of three scenes, so one odd scene cannot decide
RECENT_DAYS = 125            # about four months. Older scenes may show an earlier stage
MIN_RECENT_RADAR = 2         # radar works through cloud, so two are nearly always there
MIN_RECENT_OPTICAL = 1       # optical has real gaps from cloud and haze
START_SCENES = 12            # the first year of scenes, to include every season
START_CHANGED_DB = 3.0       # a doubling or halving of radar strength inside the first year suggests work was already under way
START_STRONG_DB = -5.0       # buildings usually return radar this strongly, so the site may already have been built

# Model
PULL_TO_ZERO = 1.0           # keeps the weights small, because 20 projects is very little to learn from
UNSURE_BELOW = 0.5           # below this the other stages together are as likely as the best one
MIN_STAGE_PHOTOS = 10        # fewer photos than this cannot show how well one stage is recognised
MIN_STAGE_PROJECTS = 3       # photos of one project look alike, so several projects are needed too
# Chosen from evaluate.py on the 20 building projects: both versions did about equally well across the stages, so the simpler one is used. Fixed before the final test.
USE_CHANGE_FROM_START = False
