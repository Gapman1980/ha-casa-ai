FROM docker.io/library/python:3.12-slim-bookworm

# sherpa-onnx (Apache 2.0) + WeSpeaker ResNet34 trained on VoxCeleb (CC BY 4.0, about 26 MB)
RUN pip install --no-cache-dir sherpa-onnx==2.0.3 numpy aiohttp \
 && python3 -c "import urllib.request; urllib.request.urlretrieve('https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/wespeaker_en_voxceleb_resnet34_LM.onnx', '/model.onnx')"

COPY app.py /app.py
CMD ["python3", "-u", "/app.py"]
