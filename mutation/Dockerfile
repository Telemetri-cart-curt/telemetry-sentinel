# Mutasyon testi ortamı (Faz 4, Aşama 4). Uygulamanın kendi Dockerfile'ından ayrıdır.
#
# Neden mutmut 2.x? mutmut 3, src/ klasörünü "src düzeni" sayıp modül adından
# "src." önekini siliyor; bu projenin testleri ise kodu "src.decision_engine"
# adıyla içe aktarıyor. mutmut 2.x kodu yerinde değiştirip test komutunu
# çalıştırdığı için içe aktarma yapısından etkilenmez. Kod konteyner içindeki
# bir kopyada değiştirilir; proje klasörü salt okunur bağlanır.
#
# Derleme (proje kökünden):
#   docker build -f mutation/Dockerfile -t telemetry-sentinel-mutmut .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_ROOT_USER_ACTION=ignore

COPY requirements.txt requirements-dev.txt /tmp/
RUN pip install --no-cache-dir -r /tmp/requirements-dev.txt "mutmut==2.5.1"

COPY mutation/run_mutmut.sh /opt/run_mutmut.sh

WORKDIR /work
ENTRYPOINT ["bash", "/opt/run_mutmut.sh"]
CMD ["say"]
