# dependencies
from grpc import StatusCode
from grpc.experimental import aio

# isort: split

# module
# isort: off
# from search.proto.genesearch_service.v1 import genesearch_pb2
# from search.proto.genesearch_service.v1 import genesearch_pb2_grpc
# from search.proto.chromosomesearch_service.v1 import chromosomesearch_pb2
# from search.proto.chromosomesearch_service.v1 import chromosomesearch_pb2_grpc
# from search.proto.chromosomeregion_service.v1 import chromosomeregion_pb2
# from search.proto.chromosomeregion_service.v1 import chromosomeregion_pb2_grpc
# NOTE: the following imports are a temporary workaround for a known protobuf
# bug; the commented imports above should be used when the bug is fixed:
# https://github.com/protocolbuffers/protobuf/issues/10075
from search import proto  # noqa: F401
from genesearch_service.v1 import genesearch_pb2, genesearch_pb2_grpc
from chromosomesearch_service.v1 import chromosomesearch_pb2, chromosomesearch_pb2_grpc
from chromosomeregion_service.v1 import chromosomeregion_pb2, chromosomeregion_pb2_grpc

# isort: on


async def gene_search(query, address):
    async with aio.insecure_channel(address) as channel:
        stub = genesearch_pb2_grpc.GeneSearchStub(channel)
        results = await stub.Search(
            genesearch_pb2.GeneSearchRequest(query=query), timeout=20
        )
        return results.genes


async def chromosome_search(query, address):
    async with aio.insecure_channel(address) as channel:
        stub = chromosomesearch_pb2_grpc.ChromosomeSearchStub(channel)
        results = await stub.Search(
            chromosomesearch_pb2.ChromosomeSearchRequest(query=query), timeout=20
        )
        return results.chromosomes


async def chromosome_region(chromosome, start, stop, address):
    async with aio.insecure_channel(address) as channel:
        stub = chromosomeregion_pb2_grpc.ChromosomeRegionStub(channel)
        try:
            response = await stub.Get(
                chromosomeregion_pb2.ChromosomeRegionGetRequest(
                    chromosome=chromosome, start=start, stop=stop
                ),
                timeout=20,
            )
        except aio.AioRpcError as error:
            if error.code() == StatusCode.NOT_FOUND:
                return []
            raise
        return [response.region]
