FROM alpine:3.22
RUN apk add --no-cache python3 git bind-tools curl tcpdump tshark chromium font-noto tzdata
COPY testar.py /testar.py
ENTRYPOINT ["python3", "-u", "/testar.py"]
