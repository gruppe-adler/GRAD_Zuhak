//! Lets a cloth roof with bones breathe in the wind (fuel station canopies).
//! In calm air the cloth barely moves; from about 8 m/s it lifts between the rafters and the hem flaps.
//! The bones only reach the free pieces of cloth: whatever is tied or lies on a pole stays where it is.
//! Bone names say what a bone does: panel_* between two rafters, gable_* over the last rafter, flap_* hem between two cords, corner_* hem beyond the last cord.
//! The same sums are in Docs/blender/props/fuel_canopies/fc_wind.py (previews and the check that no pole comes through).

[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Cloth roof with bones that lifts and flaps with the wind of the weather")]
class GZ_CanopyWindComponentClass : ScriptComponentClass
{
}

class GZ_CanopyWindComponent : ScriptComponent
{
	[Attribute("1.0", UIWidgets.Slider, "How far the cloth moves (1 = up to about 5 cm in a storm)", "0 1.5 0.05")]
	protected float m_fStrength;

	[Attribute("2.5", UIWidgets.Slider, "Wind speed (m/s) below which the cloth is practically still", "0 10 0.5")]
	protected float m_fCalmWind;

	[Attribute("15", UIWidgets.Slider, "Wind speed (m/s) at which it moves most", "5 30 0.5")]
	protected float m_fFullWind;

	[Attribute("60", UIWidgets.Slider, "Beyond this distance from the camera (m) the cloth stands still", "10 200 5")]
	protected float m_fMaxDistance;

	[Attribute("-1", UIWidgets.Slider, "Test: use this wind speed (m/s) instead of the weather's, -1 = off", "-1 30 0.5")]
	protected float m_fTestWind;

	[Attribute("0", UIWidgets.CheckBox, "Write the bones found and the wind to the log")]
	protected bool m_bLog;

	protected const float LIFT = 0.045;
	protected const float GABLE = 0.060;
	protected const float FLAP = 0.070;

	protected ref array<int> m_aBones = {};
	protected ref array<int> m_aKinds = {};       // 0 panel, 1 gable, 2 flap, 3 corner
	protected ref array<vector> m_aRest = {};     // where the bone sits, in the model
	protected ref array<vector> m_aRight = {};    // the bone's own axes, divided by their squared length: turns a shift in the model into one of the bone
	protected ref array<vector> m_aUp = {};
	protected ref array<vector> m_aForward = {};
	protected bool m_bReady;
	protected float m_fPhase;
	protected float m_fWeatherWait;
	protected float m_fSpeed;
	protected vector m_vWind;                     // direction the wind blows to, in the model

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);

		if (System.IsConsoleApp() || !GetGame() || !GetGame().InPlayMode())
			return;

		vector pos = owner.GetOrigin();
		m_fPhase = Math.Mod(Math.AbsFloat(pos[0] * 0.93 + pos[2] * 1.37), 60.0);
		owner.SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	protected bool FindBones(IEntity owner)
	{
		Animation anim = owner.GetAnimation();
		if (!anim)
			return false;

		array<string> names = {};
		anim.GetBoneNames(names);
		foreach (string boneName : names)
		{
			int kind = -1;
			if (boneName.StartsWith("panel_"))
				kind = 0;
			else if (boneName.StartsWith("gable_"))
				kind = 1;
			else if (boneName.StartsWith("flap_"))
				kind = 2;
			else if (boneName.StartsWith("corner_"))
				kind = 3;
			if (kind < 0)
				continue;

			int bone = anim.GetBoneIndex(boneName);
			vector mat[4];
			if (bone == -1 || !anim.GetBoneMatrix(bone, mat))
				continue;

			m_aBones.Insert(bone);
			m_aKinds.Insert(kind);
			m_aRest.Insert(mat[3]);
			m_aRight.Insert(mat[0] * (1.0 / Math.Max(mat[0].LengthSq(), 0.000001)));
			m_aUp.Insert(mat[1] * (1.0 / Math.Max(mat[1].LengthSq(), 0.000001)));
			m_aForward.Insert(mat[2] * (1.0 / Math.Max(mat[2].LengthSq(), 0.000001)));
		}

		if (m_bLog)
			Print(string.Format("[GZ_CanopyWind] %1 of %2 bones move the cloth", m_aBones.Count(), names.Count()), LogLevel.NORMAL);

		return !m_aBones.IsEmpty();
	}

	//------------------------------------------------------------------------------------------------
	protected void ReadWind(IEntity owner)
	{
		float speed = 2.0;
		float degrees = 45.0;
		ChimeraWorld world = ChimeraWorld.CastFrom(owner.GetWorld());
		if (world)
		{
			TimeAndWeatherManagerEntity weather = world.GetTimeAndWeatherManager();
			if (weather)
			{
				speed = weather.GetWindSpeed();
				degrees = weather.GetWindDirection();
			}
		}

		if (m_fTestWind >= 0)
			speed = m_fTestWind;

		m_fSpeed = speed;
		float rad = degrees * Math.DEG2RAD;
		m_vWind = owner.VectorToLocal(Vector(Math.Sin(rad), 0, Math.Cos(rad)));

		if (m_bLog)
			Print(string.Format("[GZ_CanopyWind] wind %1 m/s, strength %2", speed, Blow()), LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	//! 0 = calm, 1 = storm
	protected float Blow()
	{
		float t = Math.Clamp((m_fSpeed - m_fCalmWind) / Math.Max(m_fFullWind - m_fCalmWind, 0.5), 0.0, 1.0);
		return t * t * (3.0 - 2.0 * t);
	}

	//------------------------------------------------------------------------------------------------
	//! Shift of one bone in the model, in metres
	protected vector Shift(int index, float blow)
	{
		vector rest = m_aRest[index];
		int kind = m_aKinds[index];
		float side = 1.0;
		if (rest[0] < 0)
			side = -1.0;

		float gust = blow * (0.72 + 0.28 * Math.Sin(m_fPhase * 0.37) * Math.Sin(m_fPhase * 0.23 + 1.3));
		float a = m_fPhase * 2.1 - (rest[0] * m_vWind[0] + rest[2] * m_vWind[2]) * 1.6 + index * 0.7;
		float wave = 0.62 * Math.Sin(a) + 0.30 * Math.Sin(a * 1.83 + index * 1.9);
		float away = side * m_vWind[0];
		float v;

		if (kind == 0)
		{
			v = Math.Clamp(LIFT * gust * (0.45 + 0.35 * away + 0.55 * wave) + 0.0015 * wave, -0.004, 0.060);
			return Vector(side * 0.25 * v, 0.97 * v, 0);
		}

		if (kind == 1)
		{
			v = Math.Clamp(GABLE * gust * (0.30 + 0.70 * wave) + 0.0020 * wave, -0.002, 0.070);
			return Vector(side * 0.20 * v, 0.98 * v, 0);
		}

		float reach = FLAP * gust * (0.50 * away + 0.60 * wave);
		if (kind == 3)
			reach *= 1.2;

		v = Math.Clamp(reach + 0.0020 * wave, -0.002, 0.090);
		return Vector(side * v, 0.25 * Math.Max(v, 0.0), 0);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (timeSlice <= 0)
			return;

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		vector camera[4];
		world.GetCurrentCamera(camera);
		if (vector.DistanceSq(camera[3], owner.GetOrigin()) > m_fMaxDistance * m_fMaxDistance)
			return;

		if (!m_bReady)
		{
			if (!FindBones(owner))
			{
				Print("[GZ_CanopyWind] no bones found, the cloth stays still", LogLevel.WARNING);
				ClearEventMask(owner, EntityEvent.FRAME);
				return;
			}
			m_bReady = true;
		}

		m_fWeatherWait -= timeSlice;
		if (m_fWeatherWait <= 0)
		{
			ReadWind(owner);
			m_fWeatherWait = 2.0;
		}

		m_fPhase += Math.Min(timeSlice, 0.05) * (1.2 + 0.16 * Math.Min(m_fSpeed, 20.0));
		if (m_fPhase > 6000.0)
			m_fPhase = 0;

		float blow = Blow();
		Animation anim = owner.GetAnimation();
		if (!anim)
			return;

		vector mat[4];
		foreach (int i, int bone : m_aBones)
		{
			vector shift = Shift(i, blow) * m_fStrength;
			Math3D.MatrixIdentity4(mat);
			mat[3] = Vector(vector.Dot(shift, m_aRight[i]), vector.Dot(shift, m_aUp[i]), vector.Dot(shift, m_aForward[i]));
			anim.SetBoneMatrix(owner, bone, mat);
		}

		owner.Update();
	}
}
