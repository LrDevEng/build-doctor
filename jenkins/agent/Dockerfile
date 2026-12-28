FROM jenkins/inbound-agent:latest-jdk21

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        cmake g++ git libgtest-dev ninja-build \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory '*'
USER jenkins
