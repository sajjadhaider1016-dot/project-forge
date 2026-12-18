FROM python:3.12-slim
WORKDIR /srv
COPY service/ /srv/service/
USER 1000
EXPOSE 8080
CMD ["python", "service/server.py"]
