import hashlib
import os
import traceback
import json
import asyncio
import jmcomic
import tempfile

from astrbot.api import logger
from astrbot.api.event import filter, AstrMessageEvent
from astrbot.api.star import Context, Star, register
from astrbot.core.config.astrbot_config import AstrBotConfig
from astrbot.core.message.message_event_result import MessageChain
from astrbot.core.star.star_tools import StarTools
from astrbot.core.utils.astrbot_path import get_astrbot_temp_path
from astrbot.core.message.components import (
    BaseMessageComponent,
    File,
    Node,
    Nodes,
    Plain,
)


@register("JM_Downloader", "StarField Xu", "JM DL plugin", "0.0.1")
class JMDownloaderPlugin(Star):
    MAX_VIDEO_DURATION_SECONDS = 15

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.context = context
        self.config = config

        self.file_encrypt = config.get("file_encrypt", True)

        self.data_dir = StarTools.get_data_dir()

    # TODO 
    def _get_jm_client(self, userid: str):
        client = jmcomic.JmOption.default().new_jm_client()
        return client

    @filter.command_group("jm")
    def jm_cmd(self):
        pass

    @jm_cmd.command("search",  alias={'sc'})
    async def jm_sc_cmd(self, event: AstrMessageEvent):
        user_input = (event.message_str or "").strip()
        cmd_parts = user_input.split(maxsplit=3)
        if len(cmd_parts) < 3:
            yield event.plain_result("参数错误")
            return

        page = int(cmd_parts[2]) if cmd_parts[2].isdigit() and len(cmd_parts) > 3 else 1
        sc_kws = cmd_parts[3] if cmd_parts[2].isdigit() and len(cmd_parts) > 3 else " ".join(cmd_parts[2:])

        if len(sc_kws) == 0 or page <= 0:
            yield event.plain_result("参数错误")
            return

        loop = asyncio.get_running_loop()

        yield event.plain_result("搜索中.....")
        client = self._get_jm_client(event.get_sender_id())
        jm_search_res: jmcomic.JmSearchPage = await loop.run_in_executor(None, client.search_site, sc_kws, page)

        if jm_search_res.is_single_album:
            s_album = jm_search_res.single_album
            content: list[BaseMessageComponent] = [
                Plain(
                    f'[JM{s_album.id}]\r\n'
                    f'------------------------\r\n'
                    f'{s_album.name}\r\n'
                    f'------------------------\r\n'
                    f'作者: {s_album.author}\r\n'
                    f'------------------------\r\n'
                    f'标签: {" ".join(s_album.tags)}\r\n'
                    f'------------------------'
                )]
            await event.send(MessageChain(content))
            return

        search_info = (f"结果总数: {jm_search_res.total}\r\n" +
                    f"分页大小: {jm_search_res.page_size}\r\n" +
                    f"页数: {jm_search_res.page_count}\r\n" +
                    f"当前页数: {page}")

        all_nodes: list[Node] = []

        all_nodes.append(
            Node(content=[Plain(search_info)])
        )

        for aid, ainfo in jm_search_res.content:
            all_nodes.append(Node(
                    content=[
                        Plain(
                            f'[JM{aid}]\r\n'
                            f'------------------------\r\n'
                            f'{ainfo["name"]}\r\n'
                            f'------------------------\r\n'
                            f'作者: {ainfo["author"]}\r\n'
                            f'------------------------\r\n'
                            f'标签: {" ".join(ainfo["tags"])}\r\n'
                            f'------------------------')
                    ])
            )

        BATCH_SIZE = 50
        for i in range(0, len(all_nodes), BATCH_SIZE):
            batch_nodes = all_nodes[i:i+BATCH_SIZE]
            await event.send(MessageChain([Nodes(nodes=batch_nodes)]))

    @jm_cmd.command("download",  alias={'dl'})
    async def jm_dl_cmd(self, event: AstrMessageEvent, jmid: str):
        with tempfile.TemporaryDirectory() as tempdir:
            yield event.plain_result(f"接受jm下载任务{jmid}")
            loop = asyncio.get_running_loop()

            client = jmcomic.JmModuleConfig.option_class().default().new_jm_client()

            try:
                album: jmcomic.JmAlbumDetail = await loop.run_in_executor(None, client.get_album_detail, jmid)
            except jmcomic.MissingAlbumPhotoException as e:
                yield event.plain_result(f"本子{jmid}未找到\r\n可能为本子id错误 或 该漫画只对登录用户可见")
                return
            except jmcomic.JmcomicException as e:
                yield event.plain_result(f"本子{jmid}未找到\r\n{str(e)}")
                return

            file_password = hashlib.md5(album.title.encode()).digest().hex()[:6]

            info_s = (f"{album.name}\r\n" +
                        f"JMID: {album.id}\r\n" +
                        f"作者: {album.author}\r\n" +
                        f"总页数: {album.page_count}\r\n" +
                        f"总章节: {len(album)}\r\n" +
                        f"压缩包密码: {file_password if self.file_encrypt else '无'}")
            yield event.plain_result(info_s)

            opt_json = {
                "download": {
                    "image": {
                        "suffix": ".jpg"
                    }
                },
                "dir_rule": {
                    "rule": "Bd_Aid",
                    "base_dir": tempdir
                },
                "plugins": {
                    "after_album": [
                        {
                            "plugin": "zip",
                            "kwargs": {
                                "level": "photo",
                                "filename_rule": "{Pname}[JM{Pid}]"+f"{f'[{file_password}]' if self.file_encrypt else ''}",
                                "zip_dir": tempdir,
                                "delete_original_file": True,
                                **({"encrypt": {"password": f"{file_password}"}} if self.file_encrypt else {})
                            }
                        }
                    ]
                }
            }

            option = jmcomic.create_option_by_str(json.dumps(opt_json), jmcomic.PackerUtil.mode_json)

            max_retry = 5
            retry_times = 0
            while retry_times < max_retry:
                try:
                    await loop.run_in_executor(None, jmcomic.download_album, jmid, option)
                    break
                except Exception as e:
                    stack_trace = traceback.format_exc()
                    logger.error(f"{stack_trace}")
                    logger.warning("禁漫下载失败, 正在重试")
                    retry_times += 1
                    continue
            if retry_times >= max_retry:
                yield event.plain_result("下载失败")

            zip_list = os.listdir(tempdir)
            upload_list = []
            for i in zip_list:
                if i.endswith(".zip"):
                    upload_list.append({"name": i, "path": os.path.join(tempdir, i)})

            yield event.plain_result(f"下载任务文件列表\r\n{'\r\n'.join(i['name'] for i in upload_list)}") # type: ignore
            for i in upload_list:
                yield event.plain_result(f"正在上传\r\n{i['name']}")
                await event.send(MessageChain([File(i["name"], i["path"])]))
            yield event.plain_result("任务已完成")

    @jm_cmd.command("download_pdf",  alias={'dlpdf'})
    async def jm_dlpdf_cmd(self, event: AstrMessageEvent, jmid: str):
        with tempfile.TemporaryDirectory() as tempdir:
            yield event.plain_result(f"接受jm下载任务{jmid}")
            loop = asyncio.get_running_loop()

            client = jmcomic.JmModuleConfig.option_class().default().new_jm_client()

            try:
                album: jmcomic.JmAlbumDetail = await loop.run_in_executor(None, client.get_album_detail, jmid)
            except jmcomic.MissingAlbumPhotoException as e:
                yield event.plain_result(f"本子{jmid}未找到\r\n可能为本子id错误 或 该漫画只对登录用户可见")
                return
            except jmcomic.JmcomicException as e:
                yield event.plain_result(f"本子{jmid}未找到\r\n{str(e)}")
                return

            file_password = hashlib.md5(album.title.encode()).digest().hex()[:6]

            info_s = (f"{album.name}\r\n" +
                        f"JMID: {album.id}\r\n" +
                        f"作者: {album.author}\r\n" +
                        f"总页数: {album.page_count}\r\n" +
                        f"总章节: {len(album)}\r\n" +
                        f"PDF密码: {file_password if self.file_encrypt else '无'}")
            yield event.plain_result(info_s)

            opt_json = {
                "dir_rule": {
                    "rule": "Bd_Aid",
                    "base_dir": tempdir
                },
                "plugins": {
                    "after_photo": [
                        {
                            "plugin": "img2pdf",
                            "kwargs": {
                                "filename_rule": "{Pname}[JM{Pid}]"+f"{f'[{file_password}]' if self.file_encrypt else ''}",
                                "pdf_dir": tempdir,
                                "delete_original_file": True,
                                **({"encrypt": {"password": f"{file_password}"}} if self.file_encrypt else {})
                            }
                        }
                    ]
                }
            }

            option = jmcomic.create_option_by_str(json.dumps(opt_json), jmcomic.PackerUtil.mode_json)

            max_retry = 5
            retry_times = 0
            while retry_times < max_retry:
                try:
                    await loop.run_in_executor(None, jmcomic.download_album, jmid, option)
                    break
                except Exception as e:
                    stack_trace = traceback.format_exc()
                    logger.error(f"{stack_trace}")
                    logger.warning("禁漫下载失败, 正在重试")
                    retry_times += 1
                    continue
            if retry_times >= max_retry:
                yield event.plain_result("下载失败")

            zip_list = os.listdir(tempdir)
            upload_list = []
            for i in zip_list:
                if i.endswith(".pdf"):
                    upload_list.append({"name": i, "path": os.path.join(tempdir, i)})

            yield event.plain_result(f"下载任务文件列表\r\n{'\r\n'.join(i['name'] for i in upload_list)}") # type: ignore
            for i in upload_list:
                yield event.plain_result(f"正在上传\r\n{i['name']}")
                await event.send(MessageChain([File(i["name"], i["path"])]))
            yield event.plain_result("任务已完成")

    @jm_cmd.command("help")
    async def jm_help_cmd(self, event: AstrMessageEvent):
        help_str = (
            "/jm dl <禁漫车号>\r\n"
            "/jm sc <页号> <关键词>\r\n"
            "/jm dlpdf <禁漫车号>\r\n"
        )
        await event.send(event.plain_result(help_str))

    async def terminate(self):
        """可选择实现异步的插件销毁方法，当插件被卸载/停用时会调用。"""
