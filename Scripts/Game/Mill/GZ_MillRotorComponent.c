//! Turns the wheel, the shaft and the upper stone of a water mill round their own upright axis.
//! Sits on the entity of the turning model, whose origin lies on the axis. Only for the eye: every player sees it turn, nothing goes over the network.
[ComponentEditorProps(category: "Shashpul/Mill", description: "Turns the wheel, shaft and upper stone of a water mill")]
class GZ_MillRotorComponentClass : ScriptComponentClass
{
}

class GZ_MillRotorComponent : ScriptComponent
{
	[Attribute("48", UIWidgets.Slider, "Turns per minute", "0 120 1")]
	protected float m_fTurnsPerMinute;

	[Attribute("1", UIWidgets.CheckBox, "Turn against the clock, seen from above (the way the paddles of GZ_WaterMill_01 are set)")]
	protected bool m_bAgainstClock;

	[Attribute("70", UIWidgets.Slider, "Beyond this distance from the camera (m) it stands still", "10 200 5")]
	protected float m_fMaxDistance;

	[Attribute("", UIWidgets.ResourceNamePicker, "Sound project of the grinding stones, a loop. Empty = no sound", "acp")]
	protected ResourceName m_sSoundProject;

	[Attribute("SOUND_STONES", UIWidgets.EditBox, "Sound event in it")]
	protected string m_sSoundEvent;

	[Attribute("30", UIWidgets.Slider, "Beyond this distance from the camera (m) the stones are silent", "5 100 5")]
	protected float m_fSoundDistance;

	protected static const float SOUND_FADE = 500;		//!< [ms]

	protected AudioHandle m_Sound = AudioHandle.Invalid;
	protected vector m_vRest[4];
	protected float m_fAngle;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);

		if (System.IsConsoleApp() || !GetGame() || !GetGame().InPlayMode())
			return;

		owner.GetLocalTransform(m_vRest);
		owner.SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (timeSlice <= 0 || m_fTurnsPerMinute <= 0)
			return;

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		vector camera[4];
		world.GetCurrentCamera(camera);
		float distanceSq = vector.DistanceSq(camera[3], owner.GetOrigin());
		UpdateSound(owner, distanceSq < m_fSoundDistance * m_fSoundDistance);
		if (distanceSq > m_fMaxDistance * m_fMaxDistance)
			return;

		// a mill never runs quite evenly
		float step = m_fTurnsPerMinute * Math.PI2 / 60 * timeSlice * (1 + 0.04 * Math.Sin(m_fAngle * 0.31));
		if (m_bAgainstClock)
			step = -step;

		m_fAngle = Math.Repeat(m_fAngle + step, Math.PI2 * 100);
		float c = Math.Cos(m_fAngle);
		float s = Math.Sin(m_fAngle);

		// clockwise from above for a growing angle: x (right) moves towards -z
		vector turned[4];
		turned[0] = m_vRest[0] * c - m_vRest[2] * s;
		turned[1] = m_vRest[1];
		turned[2] = m_vRest[0] * s + m_vRest[2] * c;
		turned[3] = m_vRest[3];
		owner.SetLocalTransform(turned);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	protected void UpdateSound(IEntity owner, bool near)
	{
		if (m_sSoundProject.IsEmpty() || m_sSoundEvent.IsEmpty())
			return;

		bool on = m_Sound != AudioHandle.Invalid;
		if (near == on)
			return;

		if (!near)
		{
			StopSound();
			return;
		}

		vector transform[4];
		owner.GetWorldTransform(transform);
		m_Sound = AudioSystem.PlayEvent(m_sSoundProject, m_sSoundEvent, transform);
		if (m_Sound != AudioHandle.Invalid)
			return;

		// do not try again on every frame
		Print("GZ_MillRotorComponent: could not play " + m_sSoundEvent + " of " + m_sSoundProject, LogLevel.WARNING);
		m_sSoundEvent = string.Empty;
	}

	//------------------------------------------------------------------------------------------------
	protected void StopSound()
	{
		if (m_Sound == AudioHandle.Invalid)
			return;

		AudioSystem.TerminateSoundFadeOut(m_Sound, true, SOUND_FADE);
		m_Sound = AudioHandle.Invalid;
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		StopSound();
		super.OnDelete(owner);
	}
}
