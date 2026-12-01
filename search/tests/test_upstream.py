"""A source outage must reach the portal as an error instead of an empty match."""

from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

from grpc import StatusCode
from grpc.experimental import aio

from search import grpc_client


class UpstreamTests(IsolatedAsyncioTestCase):
    async def test_gene_search_uses_a_deadline_and_closes_the_channel(self):
        channel = AsyncMock()
        reply = grpc_client.genesearch_pb2.GeneSearchReply(genes=["shared"])
        with (
            patch.object(aio, "insecure_channel", return_value=channel),
            patch.object(grpc_client.genesearch_pb2_grpc, "GeneSearchStub") as stub,
        ):
            search = stub.return_value.Search = AsyncMock(return_value=reply)
            self.assertEqual(
                await grpc_client.gene_search("shared", "genes"), ["shared"]
            )
            request = search.await_args.args[0]
            self.assertEqual(request.query, "shared")
            self.assertGreater(search.await_args.kwargs["timeout"], 0)
            channel.__aexit__.assert_awaited_once()

    async def test_unavailable_upstream_and_missing_region_are_distinct(self):
        with (
            patch.object(aio, "insecure_channel", return_value=AsyncMock()),
            patch.object(
                grpc_client.chromosomeregion_pb2_grpc, "ChromosomeRegionStub"
            ) as stub,
        ):
            get = stub.return_value.Get = AsyncMock()
            get.side_effect = aio.AioRpcError(StatusCode.NOT_FOUND, (), ())
            self.assertEqual(
                await grpc_client.chromosome_region("chr", 10, 20, "regions"), []
            )
            get.side_effect = aio.AioRpcError(StatusCode.UNAVAILABLE, (), ())
            with self.assertRaises(aio.AioRpcError) as raised:
                await grpc_client.chromosome_region("chr", 10, 20, "regions")
            self.assertEqual(raised.exception.code(), StatusCode.UNAVAILABLE)
