//! NET API handler (port 5775), APIFunc "GZ_WB_BenchPlace": places the prefabs listed in $profile:GZ_BenchPlace.txt into a
//! layer of their own, in one undo step, for the render benchmark. It never deletes and never saves.
//! A line of the list: prefab|name|x y z|yaw. The report ($profile:GZ_BenchPlace_report.txt) has one line per entity:
//! name|lowest y|highest y|lowest terrain over its box|OK, OUT (sticks out of the terrain) or FAIL (not created).
//! Refuses to run when the layer already holds something of ours (names start with GZBENCH_).
class GZ_WB_BenchPlaceRequest : JsonApiStruct
{
	string action;
	string layer;

	void GZ_WB_BenchPlaceRequest()
	{
		RegV("action");
		RegV("layer");
	}
}

class GZ_WB_BenchPlaceResponse : JsonApiStruct
{
	string status;
	string message;
	string layerPath;
	int layerId;
	int placed;
	int failed;
	int sticksOut;
	int present;

	void GZ_WB_BenchPlaceResponse()
	{
		RegV("status");
		RegV("message");
		RegV("layerPath");
		RegV("layerId");
		RegV("placed");
		RegV("failed");
		RegV("sticksOut");
		RegV("present");
	}
}

class GZ_WB_BenchPlace : NetApiHandler
{
	protected static const string LIST_FILE = "$profile:GZ_BenchPlace.txt";
	protected static const string REPORT_FILE = "$profile:GZ_BenchPlace_report.txt";
	protected static const string PREFIX = "GZBENCH_";

	//------------------------------------------------------------------------------------------------
	override JsonApiStruct GetRequest()
	{
		return new GZ_WB_BenchPlaceRequest();
	}

	//------------------------------------------------------------------------------------------------
	protected int CountPresent(WorldEditorAPI api)
	{
		int found = 0;
		int count = api.GetEditorEntityCount();
		for (int i = 0; i < count; i++)
		{
			IEntitySource src = api.GetEditorEntity(i);
			if (src && src.GetName().IndexOf(PREFIX) == 0)
				found++;
		}

		return found;
	}

	//------------------------------------------------------------------------------------------------
	//! The box of the entity with all its children (cliffs, probes, props)
	protected void Grow(IEntity entity, inout vector low, inout vector high)
	{
		vector mins;
		vector maxs;
		entity.GetWorldBounds(mins, maxs);
		for (int i = 0; i < 3; i++)
		{
			low[i] = Math.Min(low[i], mins[i]);
			high[i] = Math.Max(high[i], maxs[i]);
		}

		IEntity child = entity.GetChildren();
		while (child)
		{
			Grow(child, low, high);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	override JsonApiStruct GetResponse(JsonApiStruct request)
	{
		GZ_WB_BenchPlaceRequest req = GZ_WB_BenchPlaceRequest.Cast(request);
		GZ_WB_BenchPlaceResponse resp = new GZ_WB_BenchPlaceResponse();
		resp.status = "error";
		WorldEditor editor = Workbench.GetModule(WorldEditor);
		WorldEditorAPI api;
		if (editor)
			api = editor.GetApi();

		if (!api || !api.GetWorld())
		{
			resp.message = "no world open in edit mode";
			return resp;
		}

		resp.present = CountPresent(api);
		if (req.action != "place")
		{
			resp.status = "ok";
			resp.message = "status only; action \"place\" builds";
			return resp;
		}

		if (resp.present > 0)
		{
			resp.message = "benchmark pieces are already placed";
			return resp;
		}

		if (req.layer == "")
		{
			resp.message = "layer name needed";
			return resp;
		}

		FileHandle list = FileIO.OpenFile(LIST_FILE, FileMode.READ);
		if (!list)
		{
			resp.message = "no list " + LIST_FILE;
			return resp;
		}

		array<string> lines = {};
		string line;
		while (list.ReadLine(line) >= 0)
		{
			if (line != "")
				lines.Insert(line);
		}

		list.Close();
		int subScene = api.GetCurrentSubScene();
		string active = api.GetActiveSubsceneLayer(subScene);
		api.BeginEntityAction("GZ benchmark: place all tunnel and cave pieces");
		string layer = api.CreateSubsceneLayer(subScene, req.layer);
		int layerId = api.GetSubsceneLayerId(subScene, layer);
		if (layer == "" || layerId < 0)
		{
			api.EndEntityAction();
			resp.message = "could not create the layer " + req.layer;
			return resp;
		}

		resp.layerPath = layer;
		resp.layerId = layerId;
		array<string> report = {};
		array<IEntitySource> made = {};
		foreach (string entry : lines)
		{
			array<string> part = {};
			entry.Split("|", part, false);
			if (part.Count() < 4)
				continue;

			IEntitySource src = api.CreateEntity(part[0], part[1], layerId, null, part[2].ToVector(), Vector(0, part[3].ToFloat(), 0));
			if (src)
			{
				made.Insert(src);
				resp.placed++;
			}
			else
			{
				resp.failed++;
				report.Insert(part[1] + "|0|0|0|FAIL");
			}
		}

		api.EndEntityAction();
		if (active != "")
			api.SetActiveSubsceneLayer(subScene, active);

		foreach (IEntitySource done : made)
		{
			IEntity entity = api.SourceToEntity(done);
			if (!entity)
			{
				report.Insert(done.GetName() + "|0|0|0|NOENTITY");
				continue;
			}

			vector low = entity.GetOrigin();
			vector high = low;
			Grow(entity, low, high);
			float ground = 1e9;
			for (int ix = 0; ix <= 4; ix++)
			{
				for (int iz = 0; iz <= 4; iz++)
				{
					float x = low[0] + (high[0] - low[0]) * ix * 0.25;
					float z = low[2] + (high[2] - low[2]) * iz * 0.25;
					ground = Math.Min(ground, api.GetTerrainSurfaceY(x, z));
				}
			}

			string verdict = "OK";
			if (high[1] >= ground)
			{
				verdict = "OUT";
				resp.sticksOut++;
			}

			report.Insert(string.Format("%1|%2|%3|%4|%5", done.GetName(), low[1], high[1], ground, verdict));
		}

		FileHandle file = FileIO.OpenFile(REPORT_FILE, FileMode.WRITE);
		if (file)
		{
			foreach (string text : report)
			{
				file.WriteLine(text);
			}

			file.Close();
		}

		resp.present = resp.placed;
		resp.status = "ok";
		resp.message = string.Format("%1 placed, %2 failed, %3 stick out of the terrain, layer %4", resp.placed, resp.failed, resp.sticksOut, layer);
		Print("GZ_WB_BenchPlace: " + resp.message);
		return resp;
	}
}
