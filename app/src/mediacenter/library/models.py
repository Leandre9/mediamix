"""Modèle de données de la médiathèque (SQLAlchemy 2, base SQLite).

Les dates sont stockées en UTC, sans fuseau. Les chemins d'images (affiches, fonds,
pochettes) pointent vers le cache local, jamais vers une URL distante.
"""

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

# Noms de contraintes stables : indispensables pour les migrations Alembic en mode batch.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def utcnow() -> datetime:
    """Date et heure courantes en UTC, sans fuseau (format stocké en base)."""
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Base commune de toutes les tables."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class SourceKind(StrEnum):
    """Type de source de médias."""

    LOCAL = "local"
    SMB = "smb"


class ContentType(StrEnum):
    """Type de contenu d'une source : détermine comment ses fichiers sont reconnus."""

    MOVIES = "movies"
    SHOWS = "shows"
    MUSIC = "music"


class MediaKind(StrEnum):
    """Nature d'un fichier de la médiathèque."""

    VIDEO = "video"
    AUDIO = "audio"


class MediaStatus(StrEnum):
    """Présence d'un fichier lors du dernier scan."""

    PRESENT = "present"
    MISSING = "missing"


def _enum(enum_cls: type[StrEnum]) -> Enum:
    """Enum stocké sous forme de texte (valeurs, pas noms), sans type natif."""
    return Enum(
        enum_cls,
        native_enum=False,
        create_constraint=False,
        length=16,
        values_callable=lambda cls: [member.value for member in cls],
    )


class Source(Base):
    """Dossier local ou partage SMB ajouté par l'utilisateur."""

    __tablename__ = "source"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    kind: Mapped[SourceKind] = mapped_column(_enum(SourceKind))
    content_type: Mapped[ContentType] = mapped_column(
        _enum(ContentType), server_default=ContentType.MOVIES.value
    )
    uri: Mapped[str] = mapped_column(String(1024), unique=True)
    # Clé dans le trousseau système : les identifiants ne sont jamais stockés en base.
    credential_ref: Mapped[str | None] = mapped_column(String(255))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    last_scan_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    media: Mapped[list["Media"]] = relationship(
        back_populates="source", cascade="all, delete-orphan", passive_deletes=True
    )


class Media(Base):
    """Fichier vidéo ou audio trouvé dans une source."""

    __tablename__ = "media"
    __table_args__ = (UniqueConstraint("source_id", "path", name="uq_media_source_id_path"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id", ondelete="CASCADE"), index=True)
    # Chemin relatif à la racine de la source, séparateur « / ».
    path: Mapped[str] = mapped_column(String(4096))
    kind: Mapped[MediaKind] = mapped_column(_enum(MediaKind))
    size: Mapped[int] = mapped_column(Integer)
    # Date de modification du fichier, en nanosecondes : sert au scan incrémental.
    mtime_ns: Mapped[int] = mapped_column(Integer)
    status: Mapped[MediaStatus] = mapped_column(
        _enum(MediaStatus), default=MediaStatus.PRESENT, index=True
    )
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    watched: Mapped[bool] = mapped_column(Boolean, default=False)
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    source: Mapped[Source] = relationship(back_populates="media")
    movie: Mapped["Movie | None"] = relationship(
        back_populates="media", cascade="all, delete-orphan", passive_deletes=True
    )
    episode: Mapped["Episode | None"] = relationship(
        back_populates="media", cascade="all, delete-orphan", passive_deletes=True
    )
    track: Mapped["Track | None"] = relationship(
        back_populates="media", cascade="all, delete-orphan", passive_deletes=True
    )
    playback_position: Mapped["PlaybackPosition | None"] = relationship(
        back_populates="media", cascade="all, delete-orphan", passive_deletes=True
    )


class Movie(Base):
    """Film reconnu à partir d'un fichier vidéo."""

    __tablename__ = "movie"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    media_id: Mapped[int] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), unique=True)
    title: Mapped[str] = mapped_column(String(512), index=True)
    original_title: Mapped[str | None] = mapped_column(String(512))
    year: Mapped[int | None] = mapped_column(Integer)
    overview: Mapped[str | None] = mapped_column(Text)
    runtime_min: Mapped[int | None] = mapped_column(Integer)
    genres: Mapped[list[str]] = mapped_column(JSON, default=list)
    cast: Mapped[list[str]] = mapped_column(JSON, default=list)
    poster_path: Mapped[str | None] = mapped_column(String(1024))
    backdrop_path: Mapped[str | None] = mapped_column(String(1024))
    tmdb_id: Mapped[int | None] = mapped_column(Integer, index=True)
    # Vrai quand l'utilisateur a corrigé la reconnaissance : un nouveau scan ne l'écrase pas.
    manually_matched: Mapped[bool] = mapped_column(Boolean, default=False)

    media: Mapped[Media] = relationship(back_populates="movie")


class Series(Base):
    """Série, regroupant des saisons."""

    __tablename__ = "series"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(512), index=True)
    year: Mapped[int | None] = mapped_column(Integer)
    overview: Mapped[str | None] = mapped_column(Text)
    genres: Mapped[list[str]] = mapped_column(JSON, default=list)
    cast: Mapped[list[str]] = mapped_column(JSON, default=list)
    poster_path: Mapped[str | None] = mapped_column(String(1024))
    backdrop_path: Mapped[str | None] = mapped_column(String(1024))
    tmdb_id: Mapped[int | None] = mapped_column(Integer, index=True)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)
    manually_matched: Mapped[bool] = mapped_column(Boolean, default=False)

    seasons: Mapped[list["Season"]] = relationship(
        back_populates="series", cascade="all, delete-orphan", passive_deletes=True
    )


class Season(Base):
    """Saison d'une série."""

    __tablename__ = "season"
    __table_args__ = (UniqueConstraint("series_id", "number", name="uq_season_series_id_number"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    series_id: Mapped[int] = mapped_column(ForeignKey("series.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    poster_path: Mapped[str | None] = mapped_column(String(1024))

    series: Mapped[Series] = relationship(back_populates="seasons")
    episodes: Mapped[list["Episode"]] = relationship(
        back_populates="season", cascade="all, delete-orphan", passive_deletes=True
    )


class Episode(Base):
    """Épisode d'une saison, lié à un fichier vidéo."""

    __tablename__ = "episode"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("season.id", ondelete="CASCADE"), index=True)
    media_id: Mapped[int] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), unique=True)
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str | None] = mapped_column(String(512))
    overview: Mapped[str | None] = mapped_column(Text)
    still_path: Mapped[str | None] = mapped_column(String(1024))
    tmdb_id: Mapped[int | None] = mapped_column(Integer)

    season: Mapped[Season] = relationship(back_populates="episodes")
    media: Mapped[Media] = relationship(back_populates="episode")


class Artist(Base):
    """Artiste musical."""

    __tablename__ = "artist"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(512), index=True)
    musicbrainz_id: Mapped[str | None] = mapped_column(String(36), unique=True)

    albums: Mapped[list["Album"]] = relationship(back_populates="artist")


class Album(Base):
    """Album musical."""

    __tablename__ = "album"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Nul pour une compilation sans artiste principal.
    artist_id: Mapped[int | None] = mapped_column(
        ForeignKey("artist.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(512), index=True)
    year: Mapped[int | None] = mapped_column(Integer)
    genres: Mapped[list[str]] = mapped_column(JSON, default=list)
    cover_path: Mapped[str | None] = mapped_column(String(1024))
    musicbrainz_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    favorite: Mapped[bool] = mapped_column(Boolean, default=False)

    artist: Mapped[Artist | None] = relationship(back_populates="albums")
    tracks: Mapped[list["Track"]] = relationship(back_populates="album")


class Track(Base):
    """Morceau, lié à un fichier audio."""

    __tablename__ = "track"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    media_id: Mapped[int] = mapped_column(ForeignKey("media.id", ondelete="CASCADE"), unique=True)
    album_id: Mapped[int | None] = mapped_column(
        ForeignKey("album.id", ondelete="SET NULL"), index=True
    )
    artist_id: Mapped[int | None] = mapped_column(ForeignKey("artist.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(512))
    disc_number: Mapped[int | None] = mapped_column(Integer)
    track_number: Mapped[int | None] = mapped_column(Integer)
    duration_s: Mapped[float | None] = mapped_column(Float)

    media: Mapped[Media] = relationship(back_populates="track")
    album: Mapped[Album | None] = relationship(back_populates="tracks")
    artist: Mapped[Artist | None] = relationship()


class PlaybackPosition(Base):
    """Position de reprise d'un média (une ligne par média entamé)."""

    __tablename__ = "playback_position"

    media_id: Mapped[int] = mapped_column(
        ForeignKey("media.id", ondelete="CASCADE"), primary_key=True
    )
    position_s: Mapped[float] = mapped_column(Float)
    duration_s: Mapped[float | None] = mapped_column(Float)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, index=True
    )

    media: Mapped[Media] = relationship(back_populates="playback_position")


class Extension(Base):
    """Extension installée. Le format du manifeste sera fixé par l'ADR dédié aux extensions."""

    __tablename__ = "extension"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # Identifiant déclaré dans le manifeste (unique).
    extension_id: Mapped[str] = mapped_column(String(255), unique=True)
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[str] = mapped_column(String(64))
    author: Mapped[str | None] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(64))
    # Permissions acceptées par l'utilisateur à l'installation.
    granted_permissions: Mapped[list[str]] = mapped_column(JSON, default=list)
    install_path: Mapped[str] = mapped_column(String(4096))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    installed_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
