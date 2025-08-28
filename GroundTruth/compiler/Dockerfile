FROM ubuntu:22.04

RUN apt update
RUN apt install -y git wget gcc-10 g++-10 python3 cmake

RUN wget https://archives.boost.io/release/1.65.1/source/boost_1_65_1.tar.gz
RUN tar -xzf /boost_1_65_1.tar.gz
RUN cd /boost_1_65_1 && /boost_1_65_1/bootstrap.sh
RUN update-alternatives --install /usr/bin/gcc gcc /usr/bin/gcc-10 1
RUN update-alternatives --install /usr/bin/g++ g++ /usr/bin/g++-10 1
RUN cd /boost_1_65_1 && /boost_1_65_1/b2

COPY scripts/ /scripts
COPY assets/ /assets

RUN /scripts/clone_source.sh
RUN /scripts/instrument.sh
RUN /scripts/compile.sh
