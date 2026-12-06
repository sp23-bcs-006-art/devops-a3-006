FROM jenkins/inbound-agent:3396.ve02b_5cde31b_2-5-jdk21

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates curl git python3 python3-pip python3-venv \
    && rm -rf /var/lib/apt/lists/* \
    && install -d -o jenkins -g jenkins /home/jenkins/agent

USER jenkins
