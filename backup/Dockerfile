FROM postgres:16-alpine

COPY backup.sh /backup.sh
RUN sed -i 's/\r$//' /backup.sh && chmod +x /backup.sh

CMD ["/backup.sh"]
