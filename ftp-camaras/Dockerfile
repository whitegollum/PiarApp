# La misma versión que en .python-version
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY config.py usuarios.py servidor.py nueva_camara.py ./

# Sin privilegios. Las carpetas del servidor tienen que ser de este mismo número
USER 10001:10001

EXPOSE 2121
HEALTHCHECK --interval=60s --timeout=5s --start-period=10s \
    CMD ["python", "-c", "import ftplib; ftplib.FTP().connect('127.0.0.1', 2121, 3)"]

CMD ["python", "servidor.py"]
