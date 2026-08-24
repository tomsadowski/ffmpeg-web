# src/app.py

from flask import (
    Flask,
    jsonify,
    g,
    render_template,
    request,
    redirect,
    url_for,
    send_file,
)
from celery import (
    Celery, 
    Task, 
    shared_task, 
)
from ffmpeg import FFmpeg
from celery.result import AsyncResult
import os
from pathlib import Path
from time import sleep



RUNTIME_FOLDER = Path(
    os.getenv("FFMPEG_WEB_RUNTIME", "~/.local/share/ffmpeg-web")
).expanduser().resolve()

RUNTIME_FOLDER.mkdir(parents=True, exist_ok=True)


# celery_app is created
# celery_app gets references to members of the given flask_app
# flask_app gets a reference to the new celery_app
def attach_celery_app(flask_app: Flask) -> Celery:
    # inherit from celery.Task
    class FlaskTask(Task):
        # override callable functionality
        def __call__(self, *args: object, **kwargs: object) -> object:
            # use Flask's app context
            with flask_app.app_context():
                return self.run(*args, **kwargs)

    # pass flask app name and FlaskTask definition to Celery
    # constructor
    celery_app = Celery(flask_app.name, task_cls = FlaskTask)
    # use flask app config for celery config
    celery_app.config_from_object(flask_app.config["CELERY"])
    celery_app.set_default()
    # give the flask app a reference to this celery app
    flask_app.extensions["celery"] = celery_app
    return celery_app


# includes the creation of the celery app, a
# reference to which is provided to the flask app
def create_flask_app() -> Flask:
    flask_app = Flask(__name__)
    flask_app.config.from_mapping(
        CELERY=dict(
            broker_url = "pyamqp://localhost",
            result_backend = "redis://localhost:6379/0",
            task_ignore_result = False,
            task_track_started = True,
            result_expires = 3600,
            task_serializer = 'json',
            result_serializer = 'json',
            accept_content = ['json'],
        ),
    )
    attach_celery_app(flask_app)
    return flask_app


flask_app = create_flask_app()
celery_app = flask_app.extensions["celery"]


def compress_mp3(
    input_file, output_file, quality=6, channels=1, sample_rate=22050
):
    """
    Compress an MP3 file using python-ffmpeg.
    """
    ffmpeg = (
        FFmpeg()
            .option("y")
            .input(input_file)
            .output(
                output_file,
                {
                    # Specify the MP3 codec
                    'codec:a': 'libmp3lame',
                    # Sets the VBR quality (-q:a)
                    'qscale:a': quality,
                    # Sets the number of audio channels (-ac)
                    'ac': channels,
                    # Sets the audio sample rate (-ar)
                    'ar': sample_rate,
                 }, 
            )
    )
    try:
        ffmpeg.execute()
        return True
    except Exception as e:
        print(f"Error: {e}")
        return False


@shared_task(ignore_result=False)
def run_compress_mp3(input_file, output_file):
    result = compress_mp3(input_file, output_file)
    return result


@flask_app.route('/status/<id>', methods=['GET'])
def status(id: str):
    result = AsyncResult(id)
    response = jsonify({
        'ready': result.ready(),
        'state': result.state,
    })
    return response


@flask_app.route('/download/<id>', methods=['GET'])
def download(id: str):
    output_file = RUNTIME_FOLDER / "output.mp3"
    return send_file(output_file)


@flask_app.route('/loading/<id>', methods=['GET'])
def loading(id: str):
    result = AsyncResult(id)
    return render_template('loading.html', id=id, ready=result.ready())


@flask_app.route('/', methods=['GET', 'POST'])
def upload():
    if request.method == 'GET':
        return render_template('upload.html')

    mp3_upload = request.files.get('mp3_upload')
    input_path = RUNTIME_FOLDER / mp3_upload.filename
    output_path = RUNTIME_FOLDER / 'output.mp3'
    mp3_upload.save(input_path)
    result = run_compress_mp3.delay(str(input_path), str(output_path))
    return redirect(url_for('loading', id=result.id))
