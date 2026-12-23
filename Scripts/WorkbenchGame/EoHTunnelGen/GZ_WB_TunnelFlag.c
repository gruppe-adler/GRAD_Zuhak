//! Net API handler (APIFunc "GZ_WB_TunnelFlag"): sets the tunnel pieces' no-cull test mode in play mode and counts what is
//! flagged and drawn. mode -1: only count. Modes: see GZ_TunnelExposureComponent.SetTestMode
class GZ_WB_TunnelFlagRequest : JsonApiStruct
{
	int mode = -1;

	void GZ_WB_TunnelFlagRequest()
	{
		RegV("mode");
	}
}

class GZ_WB_TunnelFlagResponse : JsonApiStruct
{
	string status;
	int mode;
	int pieces;
	int flagged;
	int drawn;

	void GZ_WB_TunnelFlagResponse()
	{
		RegV("status");
		RegV("mode");
		RegV("pieces");
		RegV("flagged");
		RegV("drawn");
	}
}

class GZ_WB_TunnelFlag : NetApiHandler
{
	override JsonApiStruct GetRequest()
	{
		return new GZ_WB_TunnelFlagRequest();
	}

	override JsonApiStruct GetResponse(JsonApiStruct request)
	{
		GZ_WB_TunnelFlagRequest req = GZ_WB_TunnelFlagRequest.Cast(request);
		GZ_WB_TunnelFlagResponse resp = new GZ_WB_TunnelFlagResponse();
		if (!GZ_Play.In(null))
		{
			resp.status = "not_in_play";
			return resp;
		}

		if (req.mode >= 0)
			GZ_TunnelExposureComponent.SetTestMode(req.mode);

		int all, flagged, drawn;
		GZ_TunnelExposureComponent.CountPieces(all, flagged, drawn);
		resp.status = "ok";
		resp.mode = GZ_TunnelExposureComponent.GetTestMode();
		resp.pieces = all;
		resp.flagged = flagged;
		resp.drawn = drawn;
		return resp;
	}
}
