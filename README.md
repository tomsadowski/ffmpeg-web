### from project root:
1) source venv/bin/activate
2) pip install -e .
3) sudo docker compose up -d (starts rabbitmq)
4) celery -A src.app worker --loglevel=info
5) flask --app src.app run

### from web browser:
1) go to `http://127.0.0.1:5000/`
2) upload mp3 file 
3) click the download notification in the browser once the job completes
