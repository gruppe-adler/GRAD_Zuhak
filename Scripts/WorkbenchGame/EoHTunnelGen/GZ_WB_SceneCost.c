//! Net API handler (APIFunc "GZ_WB_SceneCost") for GZ_SceneCost. Actions: begin (pos, ang), look (pos, ang), show / hide (group,
//! distance), spin (distance = degrees a second), lod (group, distance = level, -1 automatic), frames, reset, read, mark, drawn (writes $profile:GZ_SceneCost.txt), end
class GZ_WB_SceneCostRequest : JsonApiStruct
{
	string action;
	string pos;
	string ang;
	int group;
	int distance;

	void GZ_WB_SceneCostRequest()
	{
		RegV("action");
		RegV("pos");
		RegV("ang");
		RegV("group");
		RegV("distance");
	}
}

class GZ_WB_SceneCostResponse : JsonApiStruct
{
	string status;
	string message;
	int count;
	int frames;
	float average;
	float median;
	int slowest;

	void GZ_WB_SceneCostResponse()
	{
		RegV("status");
		RegV("message");
		RegV("count");
		RegV("frames");
		RegV("average");
		RegV("median");
		RegV("slowest");
	}
}

class GZ_WB_SceneCost : NetApiHandler
{
	override JsonApiStruct GetRequest()
	{
		return new GZ_WB_SceneCostRequest();
	}

	override JsonApiStruct GetResponse(JsonApiStruct request)
	{
		GZ_WB_SceneCostRequest req = GZ_WB_SceneCostRequest.Cast(request);
		GZ_WB_SceneCostResponse resp = new GZ_WB_SceneCostResponse();
		resp.status = "ok";
		if (req.action == "begin")
		{
			resp.message = GZ_SceneCost.Begin(req.pos.ToVector(), req.ang.ToVector());
			if (!GZ_SceneCost.Ready())
				resp.status = "error";

			return resp;
		}

		if (!GZ_SceneCost.Ready())
		{
			resp.status = "not_ready";
			return resp;
		}

		if (req.action == "look")
			GZ_SceneCost.Look(req.pos.ToVector(), req.ang.ToVector());
		else if (req.action == "show")
			resp.count = GZ_SceneCost.Show(req.group, true, req.distance);
		else if (req.action == "hide")
			resp.count = GZ_SceneCost.Show(req.group, false, req.distance);
		else if (req.action == "reset")
			GZ_SceneCost.Reset();
		else if (req.action == "read")
		{
			int frames, slowest;
			float average, median;
			GZ_SceneCost.Read(frames, average, median, slowest);
			resp.frames = frames;
			resp.average = average;
			resp.median = median;
			resp.slowest = slowest;
		}
		else if (req.action == "spin")
			GZ_SceneCost.Spin(req.distance);
		else if (req.action == "lod")
			resp.count = GZ_SceneCost.FixLod(req.group, req.distance);
		else if (req.action == "frames")
			resp.message = GZ_SceneCost.Frames();
		else if (req.action == "mark")
			GZ_SceneCost.MarkForCount();
		else if (req.action == "drawn")
			resp.count = GZ_SceneCost.WriteDrawn("$profile:GZ_SceneCost.txt");
		else if (req.action == "end")
			GZ_SceneCost.End();
		else
			resp.status = "unknown action";

		return resp;
	}
}
